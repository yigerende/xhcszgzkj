// Local production-build verification proxy. Not a production deployment service.
import http from 'node:http'
import {networkInterfaces} from 'node:os'
import {BlockList} from 'node:net'
import {readFile,stat} from 'node:fs/promises'
import {resolve,extname,sep} from 'node:path'
import {gzipSync} from 'node:zlib'
const app=process.argv[2],port=Number(process.argv[3]),root=resolve('dist',app),base=['mobile','assistant-mobile'].includes(app)?'/m/':'/'
const host=process.argv[4]||'127.0.0.1'
const lan=host!=='127.0.0.1'
const peers=new BlockList()
if(lan){
 const nic=Object.values(networkInterfaces()).flat().find(n=>n?.family==='IPv4'&&n.address===host&&!n.internal)
 if(app!=='mobile'||!nic?.cidr)throw new Error('Choose the mobile app and an assigned LAN IPv4 address')
 peers.addSubnet(host,Number(nic.cidr.split('/')[1]),'ipv4')
}
const types={'.wasm':'application/wasm','.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.svg':'image/svg+xml','.png':'image/png','.woff2':'font/woff2','.ico':'image/x-icon'}
const cache=new Map()
// A proxy must not forward either hop's connection lifetime to the other hop.
function hopHeaders(headers){
 const next={...headers}
 for(const name of String(headers.connection||'').split(','))delete next[name.trim().toLowerCase()]
 for(const name of ['connection','keep-alive','proxy-authenticate','proxy-authorization','te','trailer','transfer-encoding','upgrade'])delete next[name]
 return next
}
const server=http.createServer(async(req,res)=>{
 if(lan){
  if(!peers.check(req.socket.remoteAddress,'ipv4')||req.headers.host!==host+':'+port){
   res.writeHead(403);res.end();return
  }
  if(req.url==='/'){res.writeHead(302,{Location:'/m/'});res.end();return}
 }
 if(req.url.startsWith('/api/')||!lan&&req.url.startsWith('/actuator/')){
  const upstream=http.request({hostname:'127.0.0.1',port:18080,path:req.url,method:req.method,headers:{...hopHeaders(req.headers),host:'127.0.0.1:18080'}},r=>{res.writeHead(r.statusCode,hopHeaders(r.headers));r.on('error',()=>res.destroy());r.pipe(res)})
  upstream.on('error',()=>{if(res.headersSent){res.destroy();return}res.writeHead(502);res.end('Backend unavailable')});req.pipe(upstream);return
 }
 try{
  let url=decodeURIComponent(new URL(req.url,'http://localhost').pathname)
  if(!url.startsWith(base)){res.writeHead(404);res.end();return}
  let file=resolve(root,url.slice(base.length));if(file!==root&&!file.startsWith(root+sep)){res.writeHead(404);res.end();return}
  if(!extname(file))file=resolve(root,'index.html')
  const meta=await stat(file);let entry=cache.get(file)
  if(!entry||entry.time!==meta.mtimeMs){const bytes=await readFile(file);entry={time:meta.mtimeMs,bytes,gzip:gzipSync(bytes)};cache.set(file,entry)}
  const zipped=/\bgzip\b/.test(req.headers['accept-encoding']||'');const bytes=zipped?entry.gzip:entry.bytes
  res.writeHead(200,{'Content-Type':types[extname(file)]||'application/octet-stream','Content-Length':bytes.length,'Cache-Control':file.endsWith('index.html')?'no-cache':'public,max-age=31536000,immutable','Vary':'Accept-Encoding',...(zipped?{'Content-Encoding':'gzip'}:{})});res.end(req.method==='HEAD'?undefined:bytes)
 }catch{res.writeHead(404);res.end('Not found')}
})
server.keepAliveTimeout=60_000
server.keepAliveTimeoutBuffer=5_000
server.headersTimeout=65_000
server.listen(port,host,()=>console.log(`Production preview ${app} listening on ${host}:${port}`))
