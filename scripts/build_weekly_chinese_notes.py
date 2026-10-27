"""Attach detailed Traditional Chinese notes; leave every visible slide intact."""
from pathlib import Path
import hashlib,json,re,zipfile
import argparse
from pptx import Presentation

ROOT=Path(__file__).resolve().parents[1]

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--version',default='v1');args=parser.parse_args()
 assert re.fullmatch(r'v[1-9][0-9]*',args.version)
 doc=ROOT/'docs/presentations/weekly_20261027'
 if args.version!='v1':doc=doc/args.version
 out=ROOT/f'results/weekly_progress_20261027_{args.version}'
 source=out/'Weekly_Progress_EN.pptx';target=out/'Weekly_Progress_ZH_Notes.pptx'
 assert not target.exists(),'Preserve already delivered notes copy'
 manuscript=doc/'SPEAKER_NOTES_zh_TW.md';body=manuscript.read_text()
 matches=list(re.finditer(r'^## 第 (\d+) 頁｜(.+)$',body,re.M))
 content=json.loads((doc/'deck_content.json').read_text());assert len(matches)==len(content)
 count=len(content)
 original_sha=sha(source);prs=Presentation(source)
 slide_xml=[s._element.xml for s in prs.slides]
 for i,(match,slide,entry) in enumerate(zip(matches,prs.slides,content)):
  assert int(match[1])==i+1 and match[2]==entry['title']
  end=matches[i+1].start() if i+1<len(matches) else body.index('\n---\n',match.end())
  script=body[match.end():end].strip();assert len(script)>300
  slide.notes_slide.notes_text_frame.text=script
 prs.save(target);reopened=Presentation(target)
 assert [s._element.xml for s in reopened.slides]==slide_xml
 assert len(reopened.slides)==count
 for slide in reopened.slides:assert '這頁' in slide.notes_slide.notes_text_frame.text
 with zipfile.ZipFile(source) as a,zipfile.ZipFile(target) as b:
  original={n:hashlib.sha256(a.read(n)).hexdigest() for n in a.namelist() if n.startswith('ppt/media/')}
  actual={n:hashlib.sha256(b.read(n)).hexdigest() for n in b.namelist() if n.startswith('ppt/media/')}
  assert original==actual
 assert sha(source)==original_sha
 # Local Markdown links are retained relative to the versioned source document.
 for link in re.findall(r'\]\(([^)]+)\)',body):
  if not link.startswith(('http','#')):assert (manuscript.parent/link).exists(),link
 result=dict(status='passed',version=args.version,slides=count,chinese_manuscript_characters=len(body),page_title_mapping_exact=True,all_visible_slide_XML_exact=True,all_media_bytes_exact=True,original_English_deck_unchanged=True,original_pptx_sha256=original_sha,chinese_notes_pptx_sha256=sha(target),manuscript_sha256=sha(manuscript),builder_sha256=sha(__file__),files=dict(pptx=str(target.relative_to(ROOT)),manuscript=str(manuscript.relative_to(ROOT))))
 (doc/'CHINESE_NOTES_VALIDATION.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
 print(json.dumps(result,indent=2,ensure_ascii=False))

if __name__=='__main__':main()
