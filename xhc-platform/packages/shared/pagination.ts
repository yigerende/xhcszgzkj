export interface PageResult<T>{items:T[];total:number;page:number;pageSize:number}
export const pageQuery=(page=1,pageSize=10,extra:Record<string,string>={})=>new URLSearchParams({page:String(page),pageSize:String(pageSize),...extra}).toString()
