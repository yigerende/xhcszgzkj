/** Preserve the requested number of rows; every row fills its available width. */
export function metricRowSizes(count:number,rows:number,width:number,gap=18):number[] {
 if(count<=0)return []
 const requested=Math.min(count,Math.max(1,Math.floor(rows)))
 const readable=width>0?Math.max(1,Math.floor((width+gap)/(150+gap))):count
 const totalRows=Math.max(requested,Math.ceil(count/readable))
 const base=Math.floor(count/totalRows),remainder=count%totalRows
 return Array.from({length:totalRows},(_,i)=>base+(i<remainder?1:0))
}
