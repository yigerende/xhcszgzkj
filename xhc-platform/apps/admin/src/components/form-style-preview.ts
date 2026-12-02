import type {ModelField,ModelSchema,RecordData} from '../../../../packages/shared/model-api'

// Only used inside the inert style-library preview, never as record defaults.
export function formStylePreviewData(schema:ModelSchema):RecordData {
 const day=new Date().toISOString().slice(0,10)
 function value(field:ModelField,index:number):RecordData[string] {
  const label=field.label+'示例 '+(index+1)
  switch(field.type){
   case 'text': case 'textarea': return label
   case 'number': return (index+1)*10
   case 'money': return (index+1)*128.5
   case 'date': return day
   case 'datetime': return day+(index?'T14:30':'T09:00')
   case 'time': return index?'14:30':'09:00'
   case 'month': return day.slice(0,7)
   case 'select': return field.options[index%field.options.length]??null
   case 'multiselect': return field.options.length?[field.options[index%field.options.length]]:[]
   case 'boolean': return index===0
   case 'person': case 'department': case 'reference': return {id:'preview-only-'+index,label}
   case 'browser': return [{id:'preview-only-'+index,label}]
   case 'attachment': return [{id:'preview-only-'+index,label:'示例附件 '+(index+1)+'.pdf'}]
   // Location remains unrequested; section/nested subtables have no synthetic value.
   default: return null
  }
 }
 const data:RecordData={}
 for(const table of schema.fields.filter(f=>f.type==='subtable')){
  data[table.key]=[0,1].map(index=>{
   const row:RecordData={}
   for(const field of table.config?.fields||[])row[field.key]=value(field,index)
   const {selectionField,selectionTitle}=table.config||{}
   if(selectionField&&selectionTitle)row[selectionTitle]=row[selectionField]??null
   return row
  })
 }
 return data
}
