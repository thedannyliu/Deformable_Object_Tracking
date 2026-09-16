"""Standalone, prediction-blind manual annotation page with CSV export."""
import argparse,base64,io,json,csv
from pathlib import Path
import numpy as np
from PIL import Image

def main():
 p=argparse.ArgumentParser();p.add_argument('--clip',required=True);p.add_argument('--queries',required=True);p.add_argument('--output',required=True);a=p.parse_args()
 src=Path(a.clip);frames=np.load(src/'rgb.npy',mmap_mode='r');meta=json.loads((src/'metadata.json').read_text());queries=json.loads(Path(a.queries).read_text())
 data=[]
 for fr in frames:
  b=io.BytesIO();Image.fromarray(fr).save(b,format='JPEG',quality=85);data.append(base64.b64encode(b.getvalue()).decode())
 mapping=list(csv.DictReader((src/'frame_mapping.csv').open()))
 payload=json.dumps({'frames':data,'queries':queries,'meta':meta,'mapping':mapping}).replace('</','<\\/')
 template='''<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><title>Material point annotation</title>
<style>body{font:16px system-ui;max-width:1100px;margin:24px auto;background:#fafafa;color:#18232e}button,input,select{font:inherit;margin:5px;padding:7px}canvas{border:1px solid #888;max-width:100%;cursor:crosshair}small{color:#586573}</style>
<h2>布料 material point 獨立標註</h2><p>只標同一物理點。看不清楚請標 ambiguous；遮擋不猜位置。此頁不載入 tracker predictions。先填標註者 ID；每位標註者獨立匯出，之後裁決。</p>
<label>標註者 <input id="who" value="annotator_A"></label><select id="point"></select>
<button id="prev">← 前一幀</button><button id="next">後一幀 →</button><button id="jump">+5 幀</button>
<p id="desc"></p><canvas id="canvas"></canvas><br><input id="slider" type="range" min="0" value="0" style="width:80%"><span id="counter"></span><br>
<button data-state="occluded">遮擋</button><button data-state="out_of_frame">出畫面</button><button data-state="ambiguous">不可辨識</button><button id="clear">清除此標註</button><button id="export">匯出 CSV</button>
<p id="status"></p><small>點擊影像＝確認可見並標位置；左右鍵換幀。綠圈是本人的本幀標註。query 參考圖在下方，不是未來 GT。暫存於此瀏覽器；完成後務必匯出 CSV。播放時間只代表來源 MP4，非已驗證機器人秒數。</small>
<p>Query 參考圖（橘圈）</p><canvas id="query"></canvas>
<script>const D=PAYLOAD;let t=0;const $=id=>document.getElementById(id),c=$('canvas'),ctx=c.getContext('2d'),qc=$('query'),qctx=qc.getContext('2d');c.width=qc.width=D.meta.working_wh[0];c.height=qc.height=D.meta.working_wh[1];$('slider').max=D.frames.length-1;
for(const q of D.queries){const o=document.createElement('option');o.value=q.point_id;o.textContent=q.point_id;$('point').append(o)}
function storageKey(){return 'mu0_manual_v1:'+D.meta.clip_id+':'+$('who').value.trim()}
let records={};function load(){try{records=JSON.parse(localStorage.getItem(storageKey())||'{}')}catch(e){records={}}draw()}
function key(){return $('point').value+':'+t}function save(){localStorage.setItem(storageKey(),JSON.stringify(records));draw()}
let drawToken=0;function draw(){const token=++drawToken;const q=D.queries.find(q=>q.point_id===$('point').value);$('desc').textContent=q.description;$('slider').value=t;$('counter').textContent=t+'/'+(D.frames.length-1);$('status').textContent=Object.keys(records).length+' 筆已標；本幀：'+(records[key()]?.state||'未標');
const im=new Image();im.onload=()=>{if(token!==drawToken)return;ctx.drawImage(im,0,0);const r=records[key()];if(r?.position_labeled){ctx.strokeStyle='#00b33b';ctx.lineWidth=2;ctx.beginPath();ctx.arc(r.x,r.y,5,0,7);ctx.stroke()}};im.src='data:image/jpeg;base64,'+D.frames[t];
const qi=new Image();qi.onload=()=>{if(token!==drawToken)return;qctx.drawImage(qi,0,0);qctx.strokeStyle='orange';qctx.lineWidth=2;qctx.beginPath();qctx.arc(q.x,q.y,6,0,7);qctx.stroke()};qi.src='data:image/jpeg;base64,'+D.frames[q.frame_id]}
function mark(state,x='',y=''){if(!$('who').value.trim())return alert('請填標註者 ID');const q=D.queries.find(q=>q.point_id===$('point').value);records[key()]={clip_id:D.meta.clip_id,point_id:q.point_id,frame_id:t,source_time_sec:D.mapping[t].source_time_sec,x,y,state,position_labeled:state==='visible',visibility_labeled:state!=='ambiguous',role:q.role,annotator:$('who').value.trim(),uncertainty_px:''};save()}
c.onclick=e=>{const r=c.getBoundingClientRect();mark('visible',(e.clientX-r.left)*c.width/r.width,(e.clientY-r.top)*c.height/r.height)};
function move(n){t=Math.max(0,Math.min(D.frames.length-1,t+n));draw()}$('prev').onclick=()=>move(-1);$('next').onclick=()=>move(1);$('jump').onclick=()=>move(5);$('slider').oninput=e=>{t=+e.target.value;draw()};$('point').onchange=draw;$('who').onchange=load;
document.querySelectorAll('[data-state]').forEach(b=>b.onclick=()=>mark(b.dataset.state));$('clear').onclick=()=>{delete records[key()];save()};document.onkeydown=e=>{if(e.target.tagName==='INPUT')return;if(e.key==='ArrowRight'){e.preventDefault();move(1)}if(e.key==='ArrowLeft'){e.preventDefault();move(-1)}};
$('export').onclick=()=>{const fields=['clip_id','point_id','frame_id','source_time_sec','x','y','state','position_labeled','visibility_labeled','role','annotator','uncertainty_px'];const rows=Object.values(records).sort((a,b)=>a.point_id.localeCompare(b.point_id)||a.frame_id-b.frame_id);const esc=x=>'"'+String(x).replaceAll('"','""')+'"';const text=fields.join(',')+'\\n'+rows.map(r=>fields.map(f=>esc(r[f])).join(',')).join('\\n');const url=URL.createObjectURL(new Blob([text],{type:'text/csv'}));const link=document.createElement('a');link.href=url;link.download=D.meta.clip_id+'_'+$('who').value+'.csv';link.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};load();</script></html>'''
 Path(a.output).parent.mkdir(parents=True,exist_ok=True);Path(a.output).write_text(template.replace('PAYLOAD',payload));print(a.output)
if __name__=='__main__':main()
