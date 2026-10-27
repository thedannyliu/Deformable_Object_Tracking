"""Append verified evidence to the frozen V1 deck; preserve historical delivery."""
from pathlib import Path
import argparse,hashlib,html,json,math,re,shutil,zipfile
from html.parser import HTMLParser
from datetime import datetime,timezone
import av
from PIL import Image,ImageDraw
from pptx import Presentation
from pptx.util import Inches
import build_weekly_progress as w

ROOT=Path(__file__).resolve().parents[1]

class Movies(HTMLParser):
 def __init__(self):super().__init__();self.slide=0;self.rows=[]
 def handle_starttag(self,tag,attrs):
  a=dict(attrs)
  if tag=='section' and a.get('class')=='slide':self.slide+=1
  if tag=='video':
   style=dict(p.split(':',1) for p in a['style'].split(';') if p)
   self.rows.append(dict(slide=self.slide,file=a['src'],poster=a['poster'],**{out:float(style[key].rstrip('%')) for out,key in [('x','left'),('y','top'),('w','width'),('hh','height')]}))

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--version',required=True);parser.add_argument('--adaptation-results',required=True);parser.add_argument('--natural-results');args=parser.parse_args()
 assert re.fullmatch(r'v[2-9][0-9]*',args.version), 'Use a fresh version v2 or later'
 base=ROOT/'results/weekly_progress_20261027_v1';base_doc=ROOT/'docs/presentations/weekly_20261027';out=ROOT/f'results/weekly_progress_20261027_{args.version}';doc=base_doc/args.version
 assert not out.exists() and not doc.exists(),'Versioned outputs are immutable'
 # Read and verify completed evidence before creating any slide.
 evidence_path=Path(args.adaptation_results).resolve();evidence=json.loads(evidence_path.read_text());assert evidence['status']=='passed_matched_numeric_media_audit' and len(evidence['cases'])==6
 summary=ROOT/evidence['summary_path'];assert w.sha(summary)==evidence['summary_sha256']
 import csv
 rows=list(csv.DictReader(summary.open()));assert len(rows)==36
 for item in evidence['media']:
  assert w.sha(ROOT/item['path'])==item['sha256']
 natural_path=Path(args.natural_results).resolve() if args.natural_results else None
 natural=json.loads(natural_path.read_text()) if natural_path else None
 if natural:assert natural['status']=='completed_development_measurements'
 frozen=json.loads((base/'delivery_validation.json').read_text())
 assert w.sha(base/'Weekly_Progress_EN.pptx')==frozen['files']['Weekly_Progress_EN.pptx']['sha256']
 out.mkdir();doc.mkdir();shutil.copytree(base/'assets',out/'assets');shutil.copytree(base/'evidence',out/'evidence');(out/'previews').mkdir()
 for name in ['deck_content.json','media_manifest.json','validation.json','delivery_validation.json','SOURCES.json']:
  src=base_doc/name;shutil.copyfile(src,out/'evidence'/('v1_'+name))
 shutil.copyfile(evidence_path,out/'evidence'/evidence_path.name);shutil.copyfile(summary,out/'evidence'/summary.name)
 if natural:shutil.copyfile(natural_path,out/'evidence'/'natural_development_report.json')
 for case in evidence['cases']:
  for key in ['new_completion','scratch_completion']:
   assert w.sha(case[key])==case[key+'_sha256']
 h=w.h;h.prs=Presentation(base/'Weekly_Progress_EN.pptx')
 original=[hashlib.sha256(s._element.xml.encode()).hexdigest() for s in h.prs.slides][:-2]
 for sid in list(h.prs.slides._sldIdLst)[-2:]:
  h.prs.part.drop_rel(sid.rId);h.prs.slides._sldIdLst.remove(sid)
 h.slides=[Image.open(base/'previews'/f'slide_{i:02d}.jpg').convert('RGB') for i in range(1,27)];h.all_text=[];h.media=[]
 h.S=120;h.INK=w.INK;h.MUTED=w.MUTED;h.ASSETS=out/'assets'
 w.OUT=out;w.DOC=doc;w.ASSETS=out/'assets';w.PREV=out/'previews';w.SLIDES=json.loads((base_doc/'deck_content.json').read_text())[:-2];w.MEDIA=json.loads((base/'media_manifest.json').read_text());w.SOURCES={}
 oldmovies=Movies();oldmovies.feed((base/'review.html').read_text());w.MOVIES=oldmovies.rows;assert len(w.MOVIES)==19
 w.new('Pretrained initialization: a matched comparison','NEW VERIFIED RESULT  |  Clean L0, fixed development sources, same training budget',section='RESULT UPDATE')
 table=[]
 for kind in ['rope','rigid']:
  for regime in ['static','moving','contact']:
   pair=[next(r for r in rows if r['kind']==kind and r['regime']==regime and r['initialization']==label and r['arm']=='native') for label in ['scratch','pretrained_initialized']]
   table.append([kind.title()+' / '+regime]+[f'{float(r[key]):.3f}' if r[key]!='' else 'N/A' for key in ['object_iou','tool_color_iou_GT_present'] for r in pair])
 w.table(['Source','Object: scratch','Object: init+FT','Tool: scratch','Tool: init+FT'],table,[3.1,2.25,2.25,2.25,2.25],y=2.35,row_h=.48,size=16)
 w.text('Rigid improves on these sources; rope object IoU declines in all three.',.65,5.95,12,.38,size=20,bold=True,color=w.ACCENT)
 w.small('Color IoU; higher is better. Tool: GT-present frames only; N/A = no orange GT. One source/regime, one seed.',6.6)
 w.notes('This update compares retained pretrained dynamics against scratch dynamics after exactly the same three thousand simulation training updates. Both use the same six hundred training sources per kind, batch size four, ten-frame training clips, mixed BF16 training, and frozen simulation encoder and decoder. The fit audit verifies all five hundred and sixty-six non-dynamics state tensors exactly equal, including normalization. Only dynamics initialization changes: two hundred and thirteen released tensors are retained unchanged at initialization and the action-input projection is remapped from eight to seven inputs. This is pretrained initialization plus fine-tuning, not the unchanged released checkpoint. Evaluation uses clean inputs with no gray mask, the same observed prefix and per-frame random streams, and FP32 math attention on H200. There is one fixed validation source for each static, moving and contact regime per kind. Every source is shown; frames are not independent experimental replicates. Object IoU averages all sixty-four target frames. Tool color IoU averages only frames containing orange GT pixels; missing predictions on those frames score zero. N/A means no orange GT appears in the entire interval. Original per-frame IoU assigns one when both masks are empty; those empty cases do not establish accurate tool tracking. Their false-positive counts and all metric denominators remain in the CSV. On these six development sources, rigid object IoU improves in each regime while rope object IoU declines in each regime. These are simple diagnostic color readouts, not material-point accuracy, perceptual realism or population-level significance. The comparison cannot by itself establish a memory limitation.',evidence_path,summary)
 for kind in ['rope','rigid']:
  w.new(kind.title()+': scratch vs pretrained initialization','NEW VERIFIED RESULT  |  GT / scratch dynamics / pretrained init + fine-tune',section='RESULT UPDATE')
  for i,regime in enumerate(['static','moving','contact']):
   item=next(m for m in evidence['media'] if m['kind']==kind and m['regime']==regime)
   asset=w.video_asset(ROOT/item['path'],f'adaptation_{kind}_{regime}',kind+' '+regime+' cleanL0; source frames32..95,10fps inspection')
   x=.65+4.18*i
   w.text(regime.title(),x,2.35,3.98,.4,size=23,bold=True)
   w.movie(asset,x,3.0,3.98,1.58)
   pair=[next(r for r in rows if r['kind']==kind and r['regime']==regime and r['initialization']==label and r['arm']=='native') for label in ['scratch','pretrained_initialized']]
   w.text('Object IoU',x,4.95,3.98,.35,size=17,color=w.MUTED)
   w.text(f'{float(pair[0]["object_iou"]):.3f}  →  {float(pair[1]["object_iou"]):.3f}',x,5.42,3.98,.45,size=25,bold=True,color=w.ACCENT)
  w.small('All prespecified development sources retained. Same codec; native forecasts use only actual RGB23..31.',6.65)
  w.notes('These are the three prespecified '+kind+' development sources, arranged as static, moving and contact. Each video shows ground truth, scratch dynamics and pretrained initialization followed by the same fine-tuning budget. The ground-truth stream is an evaluation reference and never enters future prediction. Both native forecasts receive actual RGB only for frames twenty-three through thirty-one, then generate frames thirty-two through ninety-five under the same recorded actions. The videos are ten-frame-per-second inspection previews rather than proof of a physical timing claim. Lossless prediction arrays were scored before preview compression. All original numeric diagnostics and all three source videos have been retained, including failures. One visually improved source cannot establish a general result, and color overlap alone cannot establish photorealism. Natural environmental occlusion and controlled memory interventions remain separate acceptance gates.',evidence_path)
 if natural:
  w.new('Natural occlusion: development gate','NEW VERIFIED MEASUREMENT  |  Physics and geometry first; model experiments follow',section='RESULT UPDATE')
  data=[]
  for kind in ['rope','rigid']:
   rr=[r for r in natural['rows'] if r['kind']==kind];data.append([kind.title(),str(len(rr)),str(sum(r['passed'] for r in rr)),natural['selected_candidates'][kind] or 'None'])
  w.table(['Object','Development cases','Passed all gates','Selected candidate'],data,[2.5,3.1,3.1,3.4],y=2.4,row_h=.65,size=19)
  w.bullets(['32-frame uncovered prefix; at least 10 fully covered query frames.','At least 10 uncovered reappearance frames; hidden motion and shape checks.','Query-ray coverage still requires pixel/depth rendering verification.'],y=4.25,size=20,gap=.65)
  w.notes('This is a development gate on physical ground truth and geometric occlusion, not a learned world-model result. Seeds forty thousand through forty thousand and two are development sources. All candidates and failed cases are retained, and the selected candidate is the first prespecified candidate that passes every gate on all three seeds. A noncolliding static three-dimensional board blocks camera rays without changing the physical trajectory. Replaying the scene with and without the board checks exact position and velocity invariance. The complete gate requires finite bounded states, no simulation warnings, an uncovered thirty-two-frame prefix, at least ten consecutive fully covered query frames, at least ten consecutive uncovered reappearance frames, at least three centimeters of hidden-interval motion, and at least one centimeter of rope pair-distance change. Coverage here refers only to eight fixed material-point camera rays. It does not establish full-object pixel occlusion or exclude self-occlusion; renderer segmentation and depth verification are required before formal memory experiments. Changing contact tools on development data is scene engineering, not a test result. No failed scene is silently removed from a formal evaluation.',natural_path)
 for title in ['IWS Web Demo — PushT Failure Cases','IWS Web Demo — Rope Routing Failure Cases']:
  w.new(title,blank=True);w.notes('Reserved for the presenter’s own web-demo recordings and observations. No failure mechanism, screenshot or measurement has been fabricated for this page.')
 # Exact original slide XML for first26pages, including their native numeric tables.
 assert [hashlib.sha256(s._element.xml.encode()).hexdigest() for s in list(h.prs.slides)[:26]]==original
 n=len(w.SLIDES);pptx=out/'Weekly_Progress_EN.pptx';h.prs.save(pptx)
 for i,im in enumerate(h.slides,1):
  if i<=26:shutil.copyfile(base/'previews'/f'slide_{i:02d}.jpg',out/'previews'/f'slide_{i:02d}.jpg')
  else:im.save(out/'previews'/f'slide_{i:02d}.jpg',quality=92)
 h.slides[0].save(out/'Weekly_Progress_Static_Preview.pdf',save_all=True,append_images=h.slides[1:],resolution=h.S)
 sheet=Image.new('RGB',(1600,math.ceil(n/4)*250),'#E8ECEF');draw=ImageDraw.Draw(sheet)
 for i,im in enumerate(h.slides):
  x=i%4*400;y=i//4*250;sheet.paste(im.resize((400,225)),(x,y));draw.text((x+8,y+229),f'{i+1:02d}  {w.SLIDES[i]["title"][:48]}',fill='#16212D')
 sheet.save(out/'contact_sheet.jpg',quality=94)
 script='# Weekly Progress — Speaker Notes\n\nHistorical V1 section: slides1–26. Verified updates follow; final two pages remain reserved.\n\n'+'\n\n'.join(f'## Slide{i+1:02d}: {s["title"]}\n\n'+s['notes']+'\n\nSources:\n'+'\n'.join('- '+p for p in s['sources']) for i,s in enumerate(w.SLIDES))+'\n'
 (doc/'SPEAKER_NOTES_EN.md').write_text(script);(out/'SPEAKER_NOTES_EN.md').write_text(script)
 w.write(doc/'deck_content.json',w.SLIDES);w.write(out/'media_manifest.json',w.MEDIA);w.write(doc/'media_manifest.json',w.MEDIA)
 # Keep original HTML behavior and replace only the slide sections.
 oldhtml=(base/'review.html').read_text();prefix=oldhtml[:oldhtml.index('<section class="slide"')];suffix=oldhtml[oldhtml.index('<aside id="notes"'):]
 sections=[]
 for i,s in enumerate(w.SLIDES,1):
  overlays=''.join(f'<video controls preload="none" playsinline poster="{html.escape(m["poster"])}" style="left:{m["x"]:.5f}%;top:{m["y"]:.5f}%;width:{m["w"]:.5f}%;height:{m["hh"]:.5f}%" src="{html.escape(m["file"])}"></video>' for m in w.MOVIES if m['slide']==i)
  sections.append(f'<section class="slide" data-note="{html.escape(s["notes"],quote=True)}"><img src="previews/slide_{i:02d}.jpg" alt="{html.escape(s["title"])}">{overlays}</section>')
 (out/'review.html').write_text(prefix+''.join(sections)+suffix)
 reopened=Presentation(pptx);assert len(reopened.slides)==n
 for slide in reopened.slides:
  assert slide.notes_slide.notes_text_frame.text.strip()
  for shape in slide.shapes:assert shape.left>=0 and shape.top>=0 and shape.left+shape.width<=reopened.slide_width+Inches(.015) and shape.top+shape.height<=reopened.slide_height+Inches(.015)
 assert all(s['blank'] for s in w.SLIDES[-2:])
 for m in w.MEDIA.values():
  path=out/m['file'];assert w.sha(path)==m['sha256']
  with av.open(str(path)) as video:assert sum(1 for _ in video.decode(video=0))==m['frames']
 with zipfile.ZipFile(pptx) as archive:
  assert archive.testzip() is None;embedded=[p for p in archive.namelist() if p.startswith('ppt/media/') and p.endswith('.mp4')]
  assert {hashlib.sha256(archive.read(p)).hexdigest() for p in embedded}=={w.sha(out/m['file']) for m in w.MOVIES}
 assert len(embedded)==len(w.MOVIES)==25
 validation=dict(status='passed_versioned_update_checks',version=args.version,slides=n,embedded_videos=len(embedded),original_first26_slide_XML_exact=True,base_pptx_sha256=w.sha(base/'Weekly_Progress_EN.pptx'),new_result_sha256=w.sha(evidence_path),natural_result_sha256=w.sha(natural_path) if natural_path else None,all_media_fully_decoded=True,all_embedded_media_hashes_match=True,blank_pages_last=True,numeric_table='Read directly from independently audited per-source CSV; first26slide XML unchanged',native_Office_playback='Unavailable on cluster; HTML alternative included',pdf='Static Pillow layout preview, not native Office rendering',builder_sha256=w.sha(__file__),source_hashes=w.SOURCES)
 w.write(out/'validation.json',validation);w.write(doc/'validation.json',validation)
 files={}
 for name in ['Weekly_Progress_EN.pptx','Weekly_Progress_Static_Preview.pdf','review.html','SPEAKER_NOTES_EN.md']:files[name]=dict(bytes=(out/name).stat().st_size,sha256=w.sha(out/name))
 with zipfile.ZipFile(out/'Weekly_Progress_Package.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as archive:
  for p in sorted(out.rglob('*')):
   if p.is_file() and p.suffix!='.zip':archive.write(p,p.relative_to(out))
 with zipfile.ZipFile(out/'Weekly_Progress_Package.zip') as archive:assert archive.testzip() is None
 files['Weekly_Progress_Package.zip']=dict(bytes=(out/'Weekly_Progress_Package.zip').stat().st_size,sha256=w.sha(out/'Weekly_Progress_Package.zip'))
 delivery=dict(status='passed_versioned_delivery_checks',version=args.version,files=files,slides=n,movies=25,base_preserved=True,first26_slide_XML_exact=True)
 w.write(out/'delivery_validation.json',delivery);w.write(doc/'delivery_validation.json',delivery)
 latest=dict(version=args.version,updated_utc=datetime.now(timezone.utc).isoformat(),slides=n,embedded_videos=25,**{key:str((out/name).relative_to(ROOT)) for key,name in [('pptx','Weekly_Progress_EN.pptx'),('pdf_preview','Weekly_Progress_Static_Preview.pdf'),('video_presentation','review.html'),('package','Weekly_Progress_Package.zip')]},speaker_notes=str((doc/'SPEAKER_NOTES_EN.md').relative_to(ROOT)),update_policy='Only independently verified completed evidence; preserve prior deliveries and blank final two pages.')
 w.write(base_doc/'LATEST.json',latest)
 (doc/'README.md').write_text(f'# Weekly Progress {args.version}\n\n{n} slides,25embedded videos. Original V1 first26slides preserved; new matched pretrained-adaptation diagnosis follows. Final two pages remain reserved.\n\n[Editable PPTX](../../../../results/weekly_progress_20261027_{args.version}/Weekly_Progress_EN.pptx) · [Video presentation](../../../../results/weekly_progress_20261027_{args.version}/review.html) · [Package](../../../../results/weekly_progress_20261027_{args.version}/Weekly_Progress_Package.zip) · [Speaker notes](SPEAKER_NOTES_EN.md)\n\nPDF is a static layout preview. Native Office playback is not tested on this cluster.\n')
 print(json.dumps(latest,indent=2),flush=True)

if __name__=='__main__':main()
