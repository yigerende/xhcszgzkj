import {test} from 'node:test'
import assert from 'node:assert/strict'
import {parseScan} from '../packages/shared/scan-config.ts'
import {metricRowSizes} from '../packages/shared/metric-layout.ts'
test('scanner preserves leading zeros and extracts only explicit data',()=>{
 assert.equal(parseScan(' MAT:00123 ',{mode:'TEXT',formats:['QR_CODE'],prefix:'MAT:'}),'00123')
 assert.equal(parseScan('{"code":"00123","other":"ignored"}',{mode:'JSON',formats:['QR_CODE'],key:'code'}),'00123')
 assert.equal(parseScan('https://example.test/?code=00123',{mode:'URL_PARAM',formats:['QR_CODE'],key:'code'}),'00123')
})
test('scanner refuses ambiguous, executable, nested and unbounded payloads',()=>{
 const json={mode:'JSON',formats:['QR_CODE'],key:'code'},url={mode:'URL_PARAM',formats:['QR_CODE'],key:'code'}
 for(const value of ['{}','{"code":{}}','{"code":null}','{"code":[]}','not json'])assert.throws(()=>parseScan(value,json))
 for(const value of ['javascript:alert(1)','https://example.test/?code=a&code=b','https://example.test/?wrong=a'])assert.throws(()=>parseScan(value,url))
 for(const value of ['', 'a'.repeat(4097), 'a\nb'])assert.throws(()=>parseScan(value,{mode:'TEXT',formats:['QR_CODE']}))
 assert.throws(()=>parseScan('WRONG:1',{mode:'TEXT',formats:['QR_CODE'],prefix:'MAT:'}))
})
test('metric grid preserves requested rows, balances cards and adapts to narrow containers',()=>{
 assert.deepEqual(metricRowSizes(6,2,1200),[3,3])
 assert.deepEqual(metricRowSizes(6,1,1200),[6])
 assert.deepEqual(metricRowSizes(7,3,1200),[3,2,2])
 assert.deepEqual(metricRowSizes(7,5,1200),[2,2,1,1,1])
 assert.deepEqual(metricRowSizes(6,2,350,10),[2,2,2])
 assert.deepEqual(metricRowSizes(6,6,350,10),[1,1,1,1,1,1])
 assert.deepEqual(metricRowSizes(2,12,1200),[1,1])
 assert.deepEqual(metricRowSizes(0,1,1200),[])
 assert.deepEqual(metricRowSizes(12,1,290,10),Array(12).fill(1))
})
