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

def append_natural_update(path):
 audit=w.read(path);assert audit['status']=='passed_independent_GT_readback'
 assert w.sha(path.parent/'summary.csv')==audit['summary_sha256']
 candidate=audit['selected_candidates']['rope'];cases=[c for c in audit['cases'] if c['kind']=='rope' and c['candidate']==candidate]
 assert [c['seed'] for c in cases]==[40000,40001,40002] and all(c['passed'] for c in cases)
 old_path=ROOT/'docs/experiments/2026-10-27-world-memory/NATURAL_DEVELOPMENT_V4.json';old=w.read(old_path)
 failed=next(c for c in old['cases'] if c['kind']=='rope' and c['candidate']=='paddle_legacy_bend' and c['seed']==40000)
 assert w.sha(ROOT/failed['public_video'])==failed['public_video_sha256']
 w.new('A clear board view can still hide the object','V4 negative GT diagnostic  |  A percentage alone gave false reappearance',section='NATURAL OCCLUSION UPDATE')
 w.movie(w.video_asset(ROOT/failed['public_video'],'natural_v4_false_return','Physical GT; tools continue hiding the rope'),.65,2.4,7.4,4.39375)
 w.text('Only 1–2 rope\npixels remain.',8.45,2.65,4.15,1.0,size=25,bold=True,color=w.ORANGE)
 w.text('0 / 8 material points visible\nin the late saved frames.',8.45,3.85,4.1,1.2,size=21)
 w.text('Board-clear does not establish\nusable reappearance.',8.45,5.3,4.1,1.3,size=20,bold=True,color=w.ACCENT)
 w.notes('This is a failed physical GT scene, not a learned-model forecast. The board-relative occlusion ratio reaches zero while only one or two rope pixels remain in the board-off reference: the tools still hide the rope. Saved point visibility is zero in late frames. Old depth samples were not stored, so that old visibility output was inspected but not independently reclassified. Pixel denominators and intervals were independently checked. We retain the historical weak-gate measurement but reject it as usable reappearance. V5 fixes the tool motion and requires sufficient object area, known-visible fixed queries, contiguous return, and motion and deformation during the actual full-pixel interval.',old_path)
 w.new('Natural rope GT passes stronger development gates','V5  |  Three fixed development seeds; no learned-model inference',section='NATURAL OCCLUSION UPDATE')
 rows=[[str(c['seed']),str(c['full_frames']),str(c['reveal_frames']),str(c['min_return_pixels']),f'{c["min_return_known_visible_points"]} / 8',f'{1000*c["hidden_max_mean_pair_change_m"]:.1f}'] for c in cases]
 w.table(['Seed','Hidden frames','Return frames','Min pixels','Known points','Shape change (mm)'],rows,[1.1,2.0,2.0,1.7,2.0,3.3],y=2.45,row_h=.60,size=16)
 w.bullets(['Return area ≥ half the initial median; ≥4 known-visible queries.','Hidden motion and shape change measured in the full-pixel interval.','Rigid and six other rope development cases still fail; all retained.'],y=5.0,size=19,gap=.56)
 w.notes('The first prespecified rope candidate passes all three development seeds. Full board occlusion needs at least twenty reference pixels and ninety-nine percent occlusion. Return needs at least half the initial median area, no fewer than twenty pixels, four known-visible material points, and ten consecutive eligible frames. The source minima are ninety-three, eighty-nine and eighty-seven pixels, with five, seven and four known-visible points. Hidden motion is about one hundred forty-six, two hundred nineteen and two hundred eight millimeters. Shape change is maximum mean change across twenty-eight point-pair distances relative to the first full-pixel frame. Independent readback restores forty-six thousand eighty XYZ scalars and fifteen thousand three hundred sixty camera depths, plus thirty thousand seven hundred twenty visibility and knownness labels each from saved depth samples. This checks classification arithmetic, not an independent rasterizer. Six other rope cases and all three rigid cases fail stronger gates. All are retained. This is development GT acceptance, not a held-out model or memory result.',path,path.parent/'summary.csv')
 w.new('Visible history → hidden motion → reappearance','V5 physical reference  |  Board-off / board-on; all three fixed development seeds',section='NATURAL OCCLUSION UPDATE')
 for i,c in enumerate(cases):
  video=ROOT/c['video'];assert w.sha(video)==c['video_sha256'];x=.65+4.18*i
  w.text('Seed '+str(c['seed']),x,2.3,3.98,.4,size=23,bold=True)
  w.movie(w.video_asset(video,f'natural_v5_seed{c["seed"]}','Physical GT;160frames at10Hz'),x,3.0,3.98,2.363125)
  w.text(f'{c["reveal_frames"]} return frames  |  ≥{c["min_return_known_visible_points"]}/8 points',x,5.75,3.98,.7,size=19,color=w.ACCENT,bold=True)
 w.small('Both panels are physical GT. Codec, clean dynamics, and causal memory tests are subsequent gates.',6.7)
 w.notes('Both panels use the same saved physics. A passive board is present from the beginning; no extra occluder action bit switches it. Blue is rope, orange is pusher geometry, gray is the board. The tools withdraw after pushing and the rope becomes visibly measurable again. Ten-frame-per-second playback matches the recorded action intervals. All three fixed sources are shown; none was selected for visual appeal. This scene validity is a prerequisite: current-RGB reconstruction and clean native dynamics still need acceptance before history interventions. Rigid scene construction and matched cloth folds remain unfinished. These movies contain no IWS predictions.',path)


def append_pusht_update(path):
 audit=w.read(path);assert audit['status']=='passed_partial_pusht_numeric_media_audit'
 report_path=ROOT/audit['report_path'];assert w.sha(report_path)==audit['report_sha256']
 report=w.read(report_path);assert report['status']=='completed' and len(report['rows'])==10
 folder=report_path.parent
 for video in audit['videos']:assert w.sha(ROOT/video['path'])==video['sha256']
 w.new('Partial occlusion with released PushT weights','Two official real-data clips  |  Frozen checkpoint, original actions, seed 0',section='PUSHT INPUT OCCLUSION')
 for i,ep in enumerate([4,2]):
  x=.65+6.1*i;w.text(f'Episode {ep}: clean / narrow / medium / wide inputs',x,2.3,5.95,.4,size=17,bold=True)
  w.movie(w.video_asset(folder/'input_previews'/f'episode{ep}_inputs.mp4',f'pusht_partial_ep{ep}_inputs','Input-only preview; no model predictions'),x,2.9,5.95,1.704427)
 for i,label in enumerate(['History (9)','Predict RGB(t)','Observe RGB(t)','Update history']):
  x=.65+3.15*i;w.node(label,x,5.15,w=2.55,hgt=.8)
  if i<3:w.arrow(x+2.55,5.55,x+3.15,5.55)
 w.small('P1 is an added observation-update protocol. Native IWS only sees real frame 0. Synthetic 2D bars, not a physical bridge.',6.5)
 w.notes('This is a new pilot using unchanged released pusht_cam1 weights and original real-robot recordings, not the scratch-trained simulator from earlier slides. The pink T moves upward and rotates. Fixed horizontal black strips of three heights change actual encoder inputs. Both sources were selected for upward motion before model outputs, and are development data. All actions, source timestamps and seed-zero per-frame noise are paired. Native clean only observes frame zero; the P1 clean and three masked conditions predict and save frame t before encoding the real observation at t. The current observation is available only for t plus one onward. History contains at most nine prior observation latents and is replaced by the interface. Wide strips already touch the T at frame zero, and episode two wide never fully clears. These are synthetic partial-occlusion/OOD probes, not a physical bridge or a test of memory capacity. Input movies contain no model results.',path,report_path)
 w.new('Black-bar inputs affect pixels outside the bar','Matched P1 comparison  |  RGB MSE on identical outside-bar pixels; lower is better',section='PUSHT INPUT OCCLUSION')
 table=[]
 for row in report['rows']:
  if row['condition'] in ['native_clean','p1_clean']:continue
  checked=next(r for r in audit['rows'] if r['id']==row['id'])
  table.append([f"E{row['episode']} / {row['condition'][3:]}",f"{100*row['proxy_coverage_max']:.1f}%",f"{1000*row['mse_outside_bar']:.3f}",f"{1000*checked['matched_p1_clean_outside_bar_mse']:.3f}",f"{checked['outside_bar_ratio']:.2f}x"])
 w.table(['Source / bar','Max cover','MSE x1000','Clean same ROI','Ratio'],table,[2.7,2.0,2.3,2.8,2.3],y=2.45,row_h=.48,size=16)
 w.text('All six exceed the matched clean control; the effect is not monotonic in bar height.',.65,6.1,12,.55,size=19,bold=True,color=w.ACCENT)
 w.small('Cover = magenta-color proxy erased, not physical visibility. 2 development sources, 1 sampling seed; no material GT.',6.72)
 w.notes('The table excludes reconstruction frame zero and evaluates every following prediction. For each strip condition the clean control is recomputed on exactly the same outside-strip pixels, so the comparison does not merely penalize a deliberately black region against a clean photograph. RGB is scaled to zero through one, squared differences are averaged over pixels, channels and frames, and values are multiplied by one thousand for readability. Ratio is masked-condition outside-bar MSE divided by the matched P1-clean outside-bar MSE. All six cases have larger error; episode two medium is worse than wide, so monotonicity is not supported. Maximum cover is a fixed magenta-color heuristic in the original recording, not 3D visibility or material-point GT. No condition reaches ninety-nine percent proxy coverage; all are partial, not full, occlusions. Two development clips and one sampling seed cannot establish a population effect, statistical significance or a memory mechanism. Independent readback checked 7480 numeric/array entries with zero difference, full video decoding, exact inputs/actions/source times, artifact hashes, and completed Slurm steps.',path,report_path,folder/'summary.csv')
 for ep in [4,2]:
  video=next(v for v in report['overview_videos'] if v['episode']==ep)
  w.new(f'PushT episode {ep}: clean vs partial inputs','Real reference / P1 clean / narrow / medium / wide  |  Same actions and noise',section='PUSHT INPUT OCCLUSION')
  w.movie(w.video_asset(folder/video['video'],f'pusht_partial_ep{ep}_predictions','Frozen released weights; P1 predicts before observing current RGB'),.65,2.65,12.0,2.75)
  w.text('Clean predictions retain the scene; masked inputs can distort the T and the strip region.',.65,5.9,12,.6,size=20,bold=True,color=w.ACCENT)
  w.small('Raw model predictions, no output mask. Frame 0 = AE reconstruction. OOD / codec / dynamics remain possible causes.',6.65)
  w.notes('Read the five columns from left to right as the original real photograph, P1 clean, narrow strip, medium strip and wide strip predictions. Only the reference is ground truth; the other four are model outputs. No black bar has been pasted onto the generated outputs. Inputs and full three-column per-condition movies are in the experiment report. Human inspection finds recognizable real-domain appearance in clean predictions, but some masked frames have distorted or incomplete T shapes and implausible strip-associated structures. Even frame-zero autoencoder reconstruction need not preserve a pure black strip, so the artifacts cannot all be attributed to memory. Episode four ultimately clears all three strips; episode two wide remains partly intersecting throughout this clip. There is no fully hidden phase or hidden physical-state GT here. This pilot establishes an input-robustness issue under this specific P1 interface and suggests masked-image codec controls before any history-ablation claim. The complete 200 or 96 source frames are shown at ten FPS for inspection, with source timestamps printed. Playback FPS is not the acquisition rate.',path,report_path)


def append_codec_update(path):
 audit=w.read(path);assert audit['status']=='passed_independent_partial_codec_audit'
 report_path=ROOT/audit['report_path'];assert w.sha(report_path)==audit['report_sha256']
 report=w.read(report_path);folder=report_path.parent
 for video in audit['videos']:assert w.sha(ROOT/video['path'])==video['sha256']
 w.new('Masked inputs already distort the image codec','No dynamics executed  |  Outside-bar MSE x1000; each row uses exactly the same evaluation ROI',section='CODEC CONTROL UPDATE')
 table=[]
 for ep in [4,2]:
  for condition in ['narrow','medium','wide']:
   rows={r['method']:r for r in report['rows'] if r['id']==f'episode{ep}_p1_{condition}'}
   table.append([f'Ep{ep} / {condition}']+[f"{1000*rows[m]['outside_mse']:.3f}" for m in ['current_AE_privileged','raw_previous_persistence','IWS_P1_cached']]+[f"{rows['current_AE_privileged']['outside_ratio']:.2f}x"])
 w.table(['Source / bar','AE(t)*','RGB(t-1)','IWS P1','AE / clean'],table,[2.5,2.4,2.4,2.4,2.4],y=2.45,row_h=.48,size=17)
 w.text('Codec degradation exists without dynamics; this is not a memory-failure diagnosis.',.65,6.1,12,.6,size=20,bold=True,color=w.ACCENT)
 w.small('* AE(t) sees current real RGB: privileged. Other columns use only past RGB. 2 development clips, seed 0.',6.72)
 w.notes('The same released checkpoint, observations, black strips and target-frame decoder noise are used. All eight new conditions execute encoder and decoder only, zero dynamics. Current AE encodes actual masked RGB at t and is privileged; raw persistence uses only masked RGB at t minus one. The table uses the same outside-bar pixels within each row and excludes frame zero. Current AE outside-bar error is 4.98 to 7.83 times its exact same-ROI clean AE control in all six masked conditions. This establishes image degradation in the combined encoder-decoder pipeline without dynamics, but does not isolate encoder versus decoder, prove OOD is the sole cause, or imply dynamics has no problems. Clean P1 beats raw and encoded persistence on both clips. Under masks, P1 beats raw persistence in only two of six conditions, but encoded persistence in four of six; retain both. These baselines have different information than privileged AE, so errors cannot be additively decomposed. Independent readback checked 15448 numeric/array entries with zero difference, exact parent frame-zero RGB and latents on matching hardware, zero dynamics counts, full eight-video decode, hashes and actual Slurm completion.',path,report_path,folder/'summary.csv')
 w.new('Inspect reconstruction before attributing failure','Episode 4  |  Observed RGB / privileged AE(t) / AE(t-1) persistence / IWS P1(t)',section='CODEC CONTROL UPDATE')
 for i,c in enumerate(['medium','wide']):
  video=folder/f'episode4_p1_{c}.mp4';x=.65+6.1*i
  w.text(c.title()+' strip',x,2.35,5.95,.4,size=22,bold=True)
  w.movie(w.video_asset(video,f'pusht_codec_ep4_{c}','AE(t) is privileged; no dynamics in codec/persistence controls'),x,3.0,5.95,1.704427)
 w.bullets(['Artifacts can appear in AE reconstruction before dynamics.','Current AE is a diagnostic oracle, not a competing predictor.','Natural occlusion and controlled history tests still need baseline gates.'],y=5.25,size=19,gap=.48)
 w.notes('These movies show unchanged outputs, with no output overlay. The first column is the actual black-strip image, second current-image AE reconstruction, third previous-image AE persistence with target-frame decoder RNG, and fourth the cached P1 prediction. Current AE has already seen real RGB at the target frame, so it is explicitly privileged. Human inspection shows that AE can reconstruct a black strip as implausible arm-like structures, and under wide masks the T can be distorted even without dynamics. P1 can introduce further distortions, but its different temporal information prevents a simple subtraction-based causal decomposition. The simple persistence controls and all eight videos, including clean and episode two, are in the report. These findings strengthen the reason to keep synthetic-mask robustness separate from physical-memory claims.',path,report_path)


def append_cloth_update(path):
 audit=w.read(path);assert audit['status']=='passed_independent_matched_cloth_GT_audit';folder=path.parent
 assert w.sha(folder/'primary_report.json')==audit['source_report_sha256']
 w.new('Cloth folds behind identical observations','GT scene validation only  |  No learned world-model prediction on this page',section='COUNTERFACTUAL GT UPDATE')
 table=[[str(c['seed']),f"{1000*c['hidden_material_contrast_m']:.1f}",f"{1000*c['reveal_material_contrast_m']:.1f}"] for c in audit['cases']]
 w.table(['Seed','Hidden mm','Reveal mm'],table,[1.35,1.65,1.65],y=2.45,row_h=.52,size=16)
 case=audit['cases'][0];video=folder/f"seed{case['seed']}.mp4";assert w.sha(video)==case['video_sha256']
 asset=w.video_asset(video,'matched_cloth_GT_seed41000','Four GT panels: A off / B off / A on / B on. No learned forecasts.')
 with av.open(str(video)) as recording:
  frame=next(frame for i,frame in enumerate(recording.decode(video=0)) if i==139)
  Image.fromarray(frame.to_ndarray(format='rgb24')).save(asset[1],quality=94)
 w.MEDIA['matched_cloth_GT_seed41000']['poster_source_frame']=139
 w.movie(asset,5.55,2.65,7.1,2.1078125)
 w.text('25 frames: entire current RGB identical\n45 frames: valid reappearance',.65,5.15,12,1.05,size=24,bold=True,color=w.ACCENT)
 w.small('Same scene / initial state / post-release actions. Opposite material-layer order persists. Three development pairs.',6.62)
 w.notes('All four video columns are MuJoCo physical GT: A board-off reference, B board-off reference, A board-on observation and B board-on observation. The board-off reference is privileged and must never enter a normal model input. The scene, 81-vertex mesh and initial state are identical. Pre-release folding actions differ to create left-over-right versus right-over-left material configurations. Four corner grasps release at frame seventy-five, while the implicit cloth edge equality remains active; all actions match exactly from frame seventy-five onward. All three fixed development seeds have 25 full frames127 through151 with exact entire board-on RGB equality, followed by45valid return frames185 through229. The table measures mean 3D distance of the same eight material IDs across the two GT worlds, not prediction error; left-minus-right material height remains positive in A and negative in B. Independent CPU replay recomputed all six worlds, 22080 visibility labels,11040 self-occlusion labels and111780board-vertex labels, with zero vertex/projection/strain differences. Saved segmentation masks were read back, not independently rerendered. Earlier disabled-mesh and excessive-strain failures remain preserved. These results validate stimuli for Experiment B, but learned cloth codec/clean dynamics, counterfactual forecasts, memory swaps and held-out tests remain unfinished. Generated latent history can preserve information not visible in the current RGB; identical images do not imply identical native latent state.',path,folder/'primary_report.json',folder/'summary.csv')


def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--version',required=True);parser.add_argument('--adaptation-results',required=True);parser.add_argument('--natural-results');parser.add_argument('--base-version',default='v1');parser.add_argument('--natural-audit');parser.add_argument('--pusht-partial-audit');parser.add_argument('--pusht-codec-audit');parser.add_argument('--matched-cloth-audit');args=parser.parse_args()
 assert re.fullmatch(r'v[2-9][0-9]*',args.version), 'Use a fresh version v2 or later'
 assert re.fullmatch(r'v[1-9][0-9]*',args.base_version)
 catalog=ROOT/'docs/presentations/weekly_20261027';base=ROOT/f'results/weekly_progress_20261027_{args.base_version}';base_doc=catalog if args.base_version=='v1' else catalog/args.base_version;out=ROOT/f'results/weekly_progress_20261027_{args.version}';doc=catalog/args.version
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
  src=base_doc/name
  if src.exists():shutil.copyfile(src,out/'evidence'/(args.base_version+'_'+name))
 shutil.copyfile(evidence_path,out/'evidence'/evidence_path.name);shutil.copyfile(summary,out/'evidence'/summary.name)
 if natural:shutil.copyfile(natural_path,out/'evidence'/'natural_development_report.json')
 for case in evidence['cases']:
  for key in ['new_completion','scratch_completion']:
   assert w.sha(case[key])==case[key+'_sha256']
 h=w.h;h.prs=Presentation(base/'Weekly_Progress_EN.pptx')
 original=[hashlib.sha256(s._element.xml.encode()).hexdigest() for s in h.prs.slides][:-2];keep=len(original)
 for sid in list(h.prs.slides._sldIdLst)[-2:]:
  h.prs.part.drop_rel(sid.rId);h.prs.slides._sldIdLst.remove(sid)
 h.slides=[Image.open(base/'previews'/f'slide_{i:02d}.jpg').convert('RGB') for i in range(1,keep+1)];h.all_text=[];h.media=[]
 h.S=120;h.INK=w.INK;h.MUTED=w.MUTED;h.ASSETS=out/'assets'
 w.OUT=out;w.DOC=doc;w.ASSETS=out/'assets';w.PREV=out/'previews';w.SLIDES=json.loads((base_doc/'deck_content.json').read_text())[:-2];w.MEDIA=json.loads((base/'media_manifest.json').read_text());w.SOURCES={}
 oldmovies=Movies();oldmovies.feed((base/'review.html').read_text());w.MOVIES=oldmovies.rows;old_movie_count=len(w.MOVIES)
 if args.base_version=='v1':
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
 if args.natural_audit:
  audit_path=Path(args.natural_audit).resolve();append_natural_update(audit_path)
  shutil.copyfile(audit_path,out/'evidence'/'natural_v5_report.json')
  shutil.copyfile(audit_path.parent/'summary.csv',out/'evidence'/'natural_v5_summary.csv')
  shutil.copyfile(ROOT/'docs/experiments/2026-10-27-world-memory/NATURAL_DEVELOPMENT_V4.json',out/'evidence'/'natural_v4_report.json')
 if args.pusht_partial_audit:
  pusht_path=Path(args.pusht_partial_audit).resolve();append_pusht_update(pusht_path)
  shutil.copyfile(pusht_path,out/'evidence'/'pusht_partial_audit.json')
  shutil.copyfile(ROOT/w.read(pusht_path)['report_path'],out/'evidence'/'pusht_partial_report.json')
 if args.pusht_codec_audit:
  codec_path=Path(args.pusht_codec_audit).resolve();append_codec_update(codec_path)
  shutil.copyfile(codec_path,out/'evidence'/'pusht_codec_audit.json')
 if args.matched_cloth_audit:
  cloth_path=Path(args.matched_cloth_audit).resolve();append_cloth_update(cloth_path)
  shutil.copyfile(cloth_path,out/'evidence'/'matched_cloth_GT_audit.json')
 for title in ['IWS Web Demo — PushT Failure Cases','IWS Web Demo — Rope Routing Failure Cases']:
  w.new(title,blank=True);w.notes('Reserved for the presenter’s own web-demo recordings and observations. No failure mechanism, screenshot or measurement has been fabricated for this page.')
 # Exact original slide XML for first26pages, including their native numeric tables.
 assert [hashlib.sha256(s._element.xml.encode()).hexdigest() for s in list(h.prs.slides)[:keep]]==original
 n=len(w.SLIDES);pptx=out/'Weekly_Progress_EN.pptx';h.prs.save(pptx)
 for i,im in enumerate(h.slides,1):
  if i<=keep:shutil.copyfile(base/'previews'/f'slide_{i:02d}.jpg',out/'previews'/f'slide_{i:02d}.jpg')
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
 assert [hashlib.sha256(s._element.xml.encode()).hexdigest() for s in list(reopened.slides)[:keep]]==original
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
 assert len(embedded)==len(w.MOVIES)==old_movie_count+(6 if args.base_version=='v1' else 0)+(4 if args.natural_audit else 0)+(4 if args.pusht_partial_audit else 0)+(2 if args.pusht_codec_audit else 0)+(1 if args.matched_cloth_audit else 0)
 validation=dict(status='passed_versioned_update_checks',version=args.version,slides=n,embedded_videos=len(embedded),original_first26_slide_XML_exact=True,preserved_prefix_slides=keep,base_pptx_sha256=w.sha(base/'Weekly_Progress_EN.pptx'),new_result_sha256=w.sha(evidence_path),natural_result_sha256=w.sha(natural_path) if natural_path else None,natural_audit_sha256=w.sha(args.natural_audit) if args.natural_audit else None,all_media_fully_decoded=True,all_embedded_media_hashes_match=True,blank_pages_last=True,numeric_table='Read directly from independently audited per-source CSV; base visible-slide prefix unchanged',native_Office_playback='Unavailable on cluster; HTML alternative included',pdf='Static Pillow layout preview, not native Office rendering',builder_sha256=w.sha(__file__),source_hashes=w.SOURCES)
 w.write(out/'validation.json',validation);w.write(doc/'validation.json',validation)
 files={}
 code_copy=out/'evidence'/('update_'+args.version);code_copy.mkdir()
 for source_file in [Path(__file__),Path(w.__file__),Path(h.__file__)]:shutil.copyfile(source_file,code_copy/source_file.name)
 for name in ['Weekly_Progress_EN.pptx','Weekly_Progress_Static_Preview.pdf','review.html','SPEAKER_NOTES_EN.md']:files[name]=dict(bytes=(out/name).stat().st_size,sha256=w.sha(out/name))
 with zipfile.ZipFile(out/'Weekly_Progress_Package.zip','w',compression=zipfile.ZIP_DEFLATED,compresslevel=5) as archive:
  for p in sorted(out.rglob('*')):
   if p.is_file() and p.suffix!='.zip':archive.write(p,p.relative_to(out))
 with zipfile.ZipFile(out/'Weekly_Progress_Package.zip') as archive:assert archive.testzip() is None
 files['Weekly_Progress_Package.zip']=dict(bytes=(out/'Weekly_Progress_Package.zip').stat().st_size,sha256=w.sha(out/'Weekly_Progress_Package.zip'))
 delivery=dict(status='passed_versioned_delivery_checks',version=args.version,files=files,slides=n,movies=len(embedded),base_preserved=True,preserved_prefix_slides=keep,first26_slide_XML_exact=True)
 w.write(out/'delivery_validation.json',delivery);w.write(doc/'delivery_validation.json',delivery)
 latest=dict(version=args.version,updated_utc=datetime.now(timezone.utc).isoformat(),slides=n,embedded_videos=len(embedded),**{key:str((out/name).relative_to(ROOT)) for key,name in [('pptx','Weekly_Progress_EN.pptx'),('pdf_preview','Weekly_Progress_Static_Preview.pdf'),('video_presentation','review.html'),('package','Weekly_Progress_Package.zip')]},speaker_notes=str((doc/'SPEAKER_NOTES_EN.md').relative_to(ROOT)),update_policy='Only independently verified completed evidence; preserve prior deliveries and blank final two pages.')
 w.write(catalog/'LATEST.json',latest)
 (doc/'README.md').write_text(f'# Weekly Progress {args.version}\n\n{n} slides,{len(embedded)}embedded videos. Original {args.base_version} first{keep}slides preserved; verified evidence follows. Final two pages remain reserved.\n\n[Editable PPTX](../../../../results/weekly_progress_20261027_{args.version}/Weekly_Progress_EN.pptx) · [Video presentation](../../../../results/weekly_progress_20261027_{args.version}/review.html) · [Package](../../../../results/weekly_progress_20261027_{args.version}/Weekly_Progress_Package.zip) · [Speaker notes](SPEAKER_NOTES_EN.md)\n\nPDF is a static layout preview. Native Office playback is not tested on this cluster.\n')
 print(json.dumps(latest,indent=2),flush=True)

if __name__=='__main__':main()
