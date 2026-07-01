#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WiFi Guard 图形界面 —— 本地网页版（零依赖，自动打开浏览器）

用法:
    python3 gui.py

启动后会自动打开浏览器；关闭窗口后回到终端按 Ctrl+C 结束。
"""

import json
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

import scan

PORT = 8765

PAGE = r"""<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>WiFi Guard · 防偷拍设备扫描</title>
<style>
  * { box-sizing: border-box; }
  body { margin:0; font-family:-apple-system,"PingFang SC",sans-serif;
         background:#0d1117; color:#e6edf3; }
  header { padding:22px 28px; background:linear-gradient(135deg,#1f6feb,#8957e5);
           display:flex; align-items:center; gap:14px; }
  header h1 { font-size:20px; margin:0; }
  header .sub { opacity:.85; font-size:13px; }
  .wrap { max-width:980px; margin:0 auto; padding:24px 20px 60px; }
  .bar { display:flex; gap:12px; flex-wrap:wrap; align-items:center;
         margin-bottom:20px; }
  button { border:0; border-radius:10px; padding:12px 20px; font-size:15px;
           font-weight:600; cursor:pointer; color:#fff;
           background:#238636; transition:.15s; }
  button:hover { filter:brightness(1.1); }
  button.sec { background:#30363d; }
  button:disabled { opacity:.5; cursor:not-allowed; }
  label.chk { display:flex; align-items:center; gap:6px; font-size:14px;
              color:#9da7b3; cursor:pointer; }
  .meta { font-size:13px; color:#8b949e; margin-bottom:16px; }
  .cards { display:flex; gap:12px; margin-bottom:20px; flex-wrap:wrap; }
  .card { flex:1; min-width:120px; background:#161b22; border:1px solid #30363d;
          border-radius:12px; padding:16px; text-align:center; }
  .card .n { font-size:30px; font-weight:700; }
  .card .l { font-size:12px; color:#8b949e; margin-top:4px; }
  .card.high .n { color:#f85149; } .card.med .n { color:#e3b341; }
  .card.ok .n { color:#3fb950; }
  table { width:100%; border-collapse:collapse; background:#161b22;
          border-radius:12px; overflow:hidden; }
  th,td { text-align:left; padding:12px 14px; font-size:14px;
          border-bottom:1px solid #21262d; }
  th { background:#1c2128; color:#8b949e; font-weight:600; font-size:12px; }
  tr.HIGH { background:rgba(248,81,73,.10); }
  tr.MED  { background:rgba(227,179,65,.10); }
  .tag { padding:3px 9px; border-radius:20px; font-size:12px; font-weight:600;
         white-space:nowrap; }
  .tag.HIGH { background:#f85149; color:#fff; }
  .tag.MED  { background:#e3b341; color:#1d1200; }
  .tag.OK   { background:#238636; color:#fff; }
  .reason { font-size:12px; color:#8b949e; margin-top:3px; }
  .mono { font-family:ui-monospace,Menlo,monospace; font-size:13px;
          color:#a5d6ff; }
  .empty,.spin { text-align:center; padding:40px; color:#8b949e; }
  .spinner { width:34px; height:34px; border:4px solid #30363d;
             border-top-color:#1f6feb; border-radius:50%;
             animation:spin 1s linear infinite; margin:0 auto 14px; }
  @keyframes spin { to { transform:rotate(360deg); } }
  .note { background:#161b22; border:1px solid #30363d; border-left:4px solid #e3b341;
          border-radius:8px; padding:14px 16px; font-size:13px; color:#c9d1d9;
          line-height:1.7; margin-top:22px; }
  .note b { color:#e3b341; }
  #wifiBox { margin-top:22px; }
  .pill { display:inline-block; background:#30363d; border-radius:20px;
          padding:5px 12px; font-size:13px; margin:4px 4px 0 0; }
  .pill.bad { background:#f85149; color:#fff; }
</style>
</head>
<body>
<header>
  <div style="font-size:30px">🛡️</div>
  <div><h1>WiFi Guard</h1>
       <div class="sub">酒店防偷拍 · 局域网设备扫描</div></div>
</header>
<div class="wrap">
  <div class="bar">
    <button id="scanBtn" onclick="scanLan()">🔍 扫描局域网设备</button>
    <button class="sec" onclick="scanWifi()">📡 扫描周边热点</button>
    <label class="chk"><input type="checkbox" id="online" checked>
      联网查询厂商（更准）</label>
  </div>
  <div class="meta" id="meta"></div>
  <div id="cards" class="cards" style="display:none"></div>
  <div id="result"></div>
  <div id="wifiBox"></div>

  <div class="note">
    <b>⚠️ 重要提示：</b><br>
    · <b>可疑 ≠ 一定偷拍</b>：智能电视、音箱、门锁也可能被标红/黄，需结合房间实物排查。<br>
    · 酒店 WiFi 常开<b>客户端隔离</b>，扫不到别人设备属正常——此时请点「扫描周边热点」查自建热点型摄像头。<br>
    · 软件是辅助，查不到<b>插卡不联网</b>的偷拍设备。务必配合：关灯用手机镜头扫红外亮点、检查对床/卫生间的针孔小孔。
  </div>
</div>

<script>
function setBusy(b){ document.getElementById('scanBtn').disabled=b; }

async function scanLan(){
  setBusy(true);
  document.getElementById('cards').style.display='none';
  document.getElementById('meta').textContent='';
  document.getElementById('result').innerHTML=
    '<div class="spin"><div class="spinner"></div>正在探测网段内设备，约 10–20 秒…</div>';
  const online = document.getElementById('online').checked ? 1 : 0;
  try {
    const r = await fetch('/api/scan?online='+online);
    const d = await r.json();
    render(d);
  } catch(e){
    document.getElementById('result').innerHTML=
      '<div class="empty">扫描出错：'+e+'</div>';
  }
  setBusy(false);
}

function render(d){
  if(!d.ok){
    document.getElementById('result').innerHTML=
      '<div class="empty">'+d.error+'</div>'; return;
  }
  document.getElementById('meta').textContent=
    '本机 '+d.myip+' ('+d.iface+') · 网段 '+d.net;
  const devs=d.devices||[];
  const high=devs.filter(x=>x.risk=='HIGH').length;
  const med=devs.filter(x=>x.risk=='MED').length;
  const ok=devs.filter(x=>x.risk=='OK').length;
  document.getElementById('cards').style.display='flex';
  document.getElementById('cards').innerHTML=
    '<div class="card"><div class="n">'+devs.length+'</div><div class="l">发现设备</div></div>'+
    '<div class="card high"><div class="n">'+high+'</div><div class="l">⚠️高危</div></div>'+
    '<div class="card med"><div class="n">'+med+'</div><div class="l">⚠️注意</div></div>'+
    '<div class="card ok"><div class="n">'+ok+'</div><div class="l">正常</div></div>';

  if(!devs.length){
    document.getElementById('result').innerHTML=
      '<div class="empty">未发现其他设备。<br>酒店 WiFi 可能开启了客户端隔离，'+
      '请点上方「扫描周边热点」。</div>'; return;
  }
  let h='<table><thead><tr><th>IP 地址</th><th>MAC 地址</th>'+
        '<th>设备名 / 厂商</th><th>风险</th></tr></thead><tbody>';
  for(const x of devs){
    const label = (x.name&&x.vendor)?(x.name+' / '+x.vendor)
                 :(x.name||x.vendor||'(未知设备)');
    const tagtxt={HIGH:'⚠️高危',MED:'⚠️注意',OK:'正常'}[x.risk];
    h+='<tr class="'+x.risk+'"><td class="mono">'+x.ip+'</td>'+
       '<td class="mono">'+x.mac+'</td><td>'+esc(label)+
       (x.reasons&&x.reasons.length&&x.risk!='OK'
         ?'<div class="reason">依据: '+esc(x.reasons.join(', '))+'</div>':'')+
       '</td><td><span class="tag '+x.risk+'">'+tagtxt+'</span></td></tr>';
  }
  h+='</tbody></table>';
  if(d.mdns_cam&&d.mdns_cam.length)
    h+='<div class="note"><b>⚠️ mDNS 发现摄像头相关服务：</b> '+
       esc(d.mdns_cam.join(', '))+'</div>';
  document.getElementById('result').innerHTML=h;
}

async function scanWifi(){
  const box=document.getElementById('wifiBox');
  box.innerHTML='<div class="spin"><div class="spinner"></div>正在扫描周边 WiFi…</div>';
  try{
    const r=await fetch('/api/wifi'); const d=await r.json();
    if(!d.ok){ box.innerHTML='<div class="note">'+esc(d.error)+'</div>'; return; }
    let h='<div class="note"><b>📡 周边 WiFi 热点（共 '+d.total+' 个）</b><br>';
    if(d.hits&&d.hits.length){
      h+='<div style="color:#f85149;margin:8px 0"><b>⚠️ 疑似摄像头热点：</b></div>';
      for(const s of d.hits) h+='<span class="pill bad">'+esc(s)+'</span>';
    } else {
      h+='<div style="color:#3fb950;margin-top:6px">✅ 未发现名称可疑的热点。</div>';
    }
    h+='<div style="margin-top:12px;color:#8b949e">全部热点：</div>';
    for(const s of (d.ssids||[])) h+='<span class="pill">'+esc(s)+'</span>';
    h+='</div>';
    box.innerHTML=h;
  }catch(e){ box.innerHTML='<div class="note">扫描出错：'+e+'</div>'; }
}

function esc(s){ return String(s).replace(/[&<>]/g,
  c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c])); }
</script>
</body>
</html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass  # 静默

    def _send(self, code, body, ctype="application/json"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlparse(self.path)
        if path.path == "/":
            self._send(200, PAGE, "text/html")
        elif path.path == "/api/scan":
            q = parse_qs(path.query)
            online = q.get("online", ["0"])[0] == "1"
            try:
                data = scan.collect_devices(online=online)
            except Exception as e:
                data = {"ok": False, "error": str(e)}
            self._send(200, json.dumps(data, ensure_ascii=False))
        elif path.path == "/api/wifi":
            try:
                data = scan.collect_wifi()
            except Exception as e:
                data = {"ok": False, "error": str(e)}
            self._send(200, json.dumps(data, ensure_ascii=False))
        else:
            self._send(404, json.dumps({"error": "not found"}))


def main():
    url = f"http://127.0.0.1:{PORT}/"
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print("=" * 48)
    print("  🛡️  WiFi Guard 图形界面已启动")
    print(f"  浏览器打开: {url}")
    print("  结束请按 Ctrl+C")
    print("=" * 48)
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已退出。")
        server.shutdown()


if __name__ == "__main__":
    main()
