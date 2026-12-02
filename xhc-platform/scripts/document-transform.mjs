import http from 'node:http'
import {timingSafeEqual} from 'node:crypto'
import {Step} from '@tiptap/pm/transform'
import {documentSchema,validateDocument} from '../packages/shared/document-schema.mjs'

// Stateless computation only. No files, sessions, permissions or business writes live here.
const secret=process.env.XHC_DOCUMENT_TRANSFORM_SECRET
if(!secret||secret.length<32)throw Error('Missing document transformer credential')
const schema=documentSchema()
http.createServer(async(req,res)=>{
  res.setHeader('Content-Type','application/json; charset=utf-8')
  if(req.url==='/health'&&req.method==='GET'){res.end('{"ready":true}');return}
  const supplied=Buffer.from(req.headers['x-transform-key']||''),expected=Buffer.from(secret)
  if(req.method!=='POST'||req.url!=='/transform'||supplied.length!==expected.length||!timingSafeEqual(supplied,expected)){res.writeHead(403);res.end('{"message":"Denied"}');return}
  try{
    let size=0;const chunks=[]
    for await(const chunk of req){size+=chunk.length;if(size>2097152)throw Error('文档变更过大');chunks.push(chunk)}
    const body=JSON.parse(Buffer.concat(chunks).toString('utf8'))
    if(!Array.isArray(body.steps)||body.steps.length>200||!/^[a-f0-9-]{36}$/.test(body.id))throw Error('文档变更格式无效')
    validateDocument(body.content,body.id)
    let doc=schema.nodeFromJSON(body.content);doc.check()
    for(const raw of body.steps){const step=Step.fromJSON(schema,raw);const result=step.apply(doc);if(result.failed)throw Error('内容已变化，请同步后重试');doc=result.doc;doc.check();validateDocument(doc.toJSON(),body.id)}
    res.end(JSON.stringify({content:doc.toJSON()}))
  }catch{res.writeHead(400);res.end(JSON.stringify({message:'文档结构或变更无效，请检查内容并重新同步'}))}
}).listen(Number(process.env.XHC_DOCUMENT_TRANSFORM_PORT||18181),'127.0.0.1',()=>console.log('Document transformer ready on loopback'))
