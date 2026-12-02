"""Apply the approved desktop board presets through the local portal editor."""
import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from smoke import call, login
from fixture_cleanup import rows

COMPANY = "3efd873f-ec36-48b8-aee7-908d0c9b0fdf"
EMPLOYEE_MENU = "menu:custom:dd18d09bd55d4cfeb2170d48e60fd128"
RECEIPTS = ROOT / ".local/pc-layouts-20261124"
CEO_METRICS = {
    "overview_sales": ["revenue"], "overview_receivables": ["ar"],
    "overview_stock": ["stock", "slow"], "overview_performance": ["score"],
    "overview_efficiency": ["per_capita"], "overview_returns": ["multiple"]
}
SALES = {"销售工作台","客户管理 · 移动工作台","我的营销业绩","营销门户","营销管理门户","营销业务工作台"}

# Row order follows the approved artboards. Each entry references a real configured widget.
def configure_rows(c, active):
    name, layout = c["name"], c["desktopLayout"]
    page = c["pages"][0]["id"]
    widgets = {w["id"]: w for w in c["widgets"] if w.get("desktopVisible",True) and w["pageId"]==page}

    def copy_widget(source, key, title=None):
        if key in widgets:return
        widget = deepcopy(source)
        widget.update(id=key,pageId=page,mobileVisible=False,desktopVisible=True)
        if title:widget["title"]=title
        widgets[key]=widget
        c["widgets"].append(widget)

    def place(region, *keys):
        for index,key in enumerate(keys):
            if key in widgets:
                widgets[key].setdefault("appearance",{}).update(desktopRegion=region,desktopOrder=index)

    def chart(key, style):
        if key in widgets and widgets[key]["type"]=="composition":
            widgets[key].setdefault("appearance",{})["desktopChart"]=style

    def peer_widget(peer,key):
        return next(w for w in active[peer]["widgets"] if w["id"]==key)

    if layout=="panorama":
        for key,new_id,title in [("supply_kpis","pc_operations","业务进展"),
                                 ("finance_risks","pc_risks","经营预警")]:
            src=peer_widget("CEO驾驶舱",key)
            page_cfg=next(p for p in active["CEO驾驶舱"]["pages"] if p["id"]==src["pageId"])
            if not page_cfg.get("audience"):copy_widget(src,new_id,title)
        place("analysis","overview_revenue_trend","pc_operations","pc_risks")
        place("context","main_sales_rank","main_aging","overview_aging_mix","overview_performance_mix")
        place("ledger","main_orders","main_payments","main_customer_list","main_targets")
        place("more","main_pipeline","main_task_mix")
        chart("overview_performance_mix","donut")
        chart("overview_aging_mix","segmented")

        def presentation(key,panel,title=None):
            if key in widgets:
                appearance=widgets[key]["appearance"]
                appearance["desktopPanel"]=panel
                if title:appearance["desktopTitle"]=title

        # These definitions exist only on the PC overview. All model/field permissions
        # and snapshot rules are still applied by the analytics service.
        def count(key,label,model,version,description,filters=None,date=None):
            base=deepcopy(peer_widget("CEO驾驶舱","research_overview")["analysis"]["metrics"][0])
            base.update(id=key,label=label,description=description,formulaNote=description,
                        sourceId=model,schemaVersion=version,versionScope="compatible",aggregation="count",
                        dateField=date or "@created",timeMode="period" if date else "snapshot",
                        snapshotMode="all",snapshotGroupField="",valueField="",secondField="",
                        scopePersonField="",scopeDepartmentField="",unit="项",statuses=[],
                        filters=[{"field":f,"value":v} for f,v in (filters or [])],warning=None,target=None)
            return base

        def crm_count(key,label,source,statuses,description):
            m=deepcopy(peer_widget("CEO驾驶舱","overview_sales")["analysis"]["metrics"][3])
            m.update(id=key,label=label,description=description,formulaNote=description,sourceId=source,
                     valueField="",secondField="",statuses=statuses,aggregation="count",timeMode="snapshot",
                     dateField="@created",unit="笔",precision=0,filters=[])
            return m

        widgets["pc_operations"]["analysis"]["metrics"]=[
            count("projects","研发项目","rd_project",5,"授权范围内登记的研发项目"),
            count("inbound","采购催交","sc_delivery",2,"供应商交期处于催交中的记录",[("status","催交中")]),
            crm_count("outbound","待发订单","orders",["待交付","部分交付"],"待交付及部分交付的销售订单"),
            count("delivery","期间交付","rd_delivery",3,"按实际交付日期统计的研发交付物",date="delivered_on")]
        widgets["pc_risks"]["analysis"]["metrics"]=[
            count("quality","库存预警","sc_aging",2,"识别为呆滞的库存分析记录",[("risk","呆滞")]),
            count("shortage","缺料预警","sc_shortage",2,"已确认缺口的物料记录",[("status","已确认缺口")]),
            count("expedite","交付预警","sc_delivery",2,"仍在催交中的供应商交期记录",[("status","催交中")])]
        original=next((w for w in c["widgets"] if w["id"]=="rd_ceo_projects"),None)
        if original:
            # Reuse the authorized original across topics; drop only our exact generated copy.
            clone=widgets.get("pc_projects")
            if clone:
                expected=deepcopy(original)
                expected.update(id="pc_projects",title="重点项目",pageId=page,mobileVisible=False,desktopVisible=True)
                expected["appearance"].update(desktopRegion="analysis",desktopOrder=2)
                if clone==expected:
                    c["widgets"].remove(clone)
                    del widgets["pc_projects"]
        else:
            copy_widget(peer_widget("CEO驾驶舱","rd_ceo_projects"),"pc_projects","重点项目")
        detail_id="pc_projects" if "pc_projects" in widgets else "rd_ceo_projects"
        copy_widget(widgets["overview_performance"],"pc_headlines","经营指标")
        card=widgets["pc_headlines"]
        def metric(key,mid,label):
            item=deepcopy(next(m for m in widgets[key]["analysis"]["metrics"] if m["id"]==mid))
            item["label"]=label
            return item
        progress=count("completion","绩效达成","pm_progress",1,"按跟进日期统计，本月已登记绩效跟进完成比例的平均值",date="happened")
        progress.update(aggregation="avg",valueField="completion",unit="%",precision=1)
        card["analysis"]["metrics"]=[metric("overview_sales","orders","销售业绩"),metric("overview_receivables","ar","应收余额"),
            metric("overview_stock","stock","在库金额"),metric("overview_stock","slow","呆滞库存"),progress,
            metric("overview_efficiency","per_capita","人均产出")]
        if any(widgets[k]["audience"]!=card["audience"] for k in ("overview_sales","overview_receivables","overview_stock","overview_efficiency")):
            raise ValueError("经营首页指标的组件范围不同，需分别授权")
        card["appearance"]["desktopMetrics"]=[m["id"] for m in card["analysis"]["metrics"]]
        place("headline","pc_headlines","overview_returns")
        place("more","overview_sales","overview_receivables","overview_stock","overview_performance","overview_efficiency")

        copy_widget(widgets["overview_aging_mix"],"pc_stock_mix","库存分布")
        stock=widgets["pc_stock_mix"]["analysis"]
        stock.update(metrics=[deepcopy(widgets["overview_stock"]["analysis"]["metrics"][0])],dimension="warehouse",chart="segmented")
        widgets["pc_operations"]["appearance"]["desktopDetail"]=detail_id
        place("analysis","overview_revenue_trend","pc_operations","pc_projects","pc_risks")
        place("context","main_sales_rank","main_aging","pc_stock_mix","overview_performance_mix")
        place("more","overview_aging_mix")
        presentation("pc_operations","progress")
        presentation("pc_risks","alerts")
        for key,icon,metrics in [
            ("pc_operations","kanban",{"projects":"flask","inbound":"truck","outbound":"package","delivery":"clipboardCheck"}),
            ("pc_risks","bell",{"quality":"warehouse","shortage":"boxes","expedite":"clock"}),
        ]:
            widgets[key]["appearance"]["icon"]=icon
            for m in widgets[key]["analysis"]["metrics"]:
                m["icon"]=metrics[m["id"]]
        presentation("main_sales_rank","ranking","销售贡献")
        presentation("main_aging","exposure")
        presentation("pc_stock_mix","exposure")
        presentation("overview_performance_mix","organization","组织效能")
        for key,panel,title,order in [("main_targets","targets","经营目标明细",0),("finance_kpis","financials","财务与成本",1)]:
            source=next((w for w in c["widgets"] if w["id"]==key),None)
            if not source:
                copy_widget(peer_widget("CEO驾驶舱",key),key)
                source=widgets[key]
            appearance=source.setdefault("appearance",{})
            if source["pageId"]==page:
                appearance.update(desktopPanel=panel,desktopTitle=title,desktopOrder=order,desktopRegion="ledger")
            else:
                appearance["desktopMirror"]={"page":page,"panel":panel,"title":title,"order":order}
        ledger_columns={
            "main_orders":["number","name","customer","amount","expected_date","erp_no","owner","status"],
            "main_customer_list":["number","name","owner","level","last_follow_at","next_follow","followup_state","status"],
            "main_payments":["number","name","customer","amount","paid_date","reference","owner","status"],
        }
        for index,(key,columns) in enumerate(ledger_columns.items()):
            if key not in widgets:copy_widget(peer_widget("CEO驾驶舱",key),key)
            widgets[key].setdefault("appearance",{}).update(desktopPanel="table",desktopColumns=columns,
                                                            desktopRegion="attention",desktopOrder=index)
        widgets["main_payments"]["appearance"]["desktopStatus"]="已登记"
        if name=="CEO驾驶舱工作台":
            place("more","executive_summary","executive_stock_book","executive_profit_book")
            if "main_sales_rank" not in widgets:copy_widget(peer_widget("CEO驾驶舱","main_sales_rank"),"main_sales_rank")
            place("context","main_sales_rank","main_aging","pc_stock_mix","overview_performance_mix")
            presentation("main_sales_rank","ranking","销售贡献")
        trend=widgets["overview_revenue_trend"]
        trend["appearance"]["desktopTitle"]="经营趋势"
        amounts=deepcopy(trend["analysis"])
        amounts["metrics"]=[metric("overview_sales","orders","销售业绩"),metric("overview_receivables","payments","实际回款")]
        rates=deepcopy(trend["analysis"])
        rates["metrics"]=[metric("overview_sales","margin","毛利率"),deepcopy(progress)]
        trend["appearance"]["desktopTrends"]={"amount":amounts,"ratio":rates}

    elif layout=="finance":
        place("analysis","role_activity_trend","desk_trend","role_workload_status","desk_aging")
        place("ledger","profit","batches","desk_receivables","desk_payables")
        place("context","position","payment","calculations","payroll_batches")
        place("attention","daily_tasks","desk_schedule","daily_calendar","desk_actions")
        chart("role_workload_status","donut")
        chart("desk_aging","donut")
    elif layout=="erp":
        place("analysis","sales_order_trend","order_trend","workspace_trend","sales_pipeline","workspace_mix","ar_progress","customer_mix","desk_composition","desk_goal","my_target","work","records_0","my_receivables")
        place("ledger","desk_actions","links","personal_links","sales_monthly_progress","crm_orders","crm_quotes","my_orders","my_followups","crm_activities","my_inventory")
        place("attention","desk_calendar","daily_tasks","sales_my_receivables","my_customers","records_2","my_performance")
        place("context","my_opportunities","my_quotes","crm_payments")
        chart("ar_progress","donut")
        chart("customer_mix","donut")
        chart("desk_composition","donut")
        if name=="客户管理 · 移动工作台":
            for key in ("sales_pipeline","ar_progress"):
                copy_widget(peer_widget("销售工作台",key),"pc_"+key)
            place("analysis","sales_order_trend","pc_sales_pipeline","pc_ar_progress","desk_goal")
            place("more","desk_composition","desk_trend")
            chart("pc_ar_progress","donut")
    elif layout=="hub" and name!="企业通讯录":
        if "role_workload_status" in widgets:
            peer={"研发门户":"研发管理 · 移动工作台","人事门户":"人事管理 · 移动工作台",
                  "采购门户":"采购库存管理 · 移动工作台","仓库门户":"采购库存管理 · 移动工作台"}.get(name)
            if peer:
                copy_widget(peer_widget(peer,"desk_metrics"),"pc_role_metrics")
                place("headline","pc_role_metrics")
            place("analysis","daily_tasks","role_activity_trend","role_workload_status")
            place("ledger","my_tasks","attendance","my_delivery","my_receipts","my_orders","team_projects","pm_reviews","aging")
            place("attention","team_overdue","my_shortage","my_issues","daily_calendar","daily_shortcuts")
            chart("role_workload_status","donut")
        else:
            place("analysis","work","daily_tasks","desk_workload","desk_stages","desk_trend","score_trend","desk_composition","grade_distribution")
            place("ledger","my_tasks","desk_delivery","my_receipts","my_issues","desk_onboard","desk_probation","reviews","goals","sales_monthly_progress")
            place("attention","desk_schedule","desk_interviews","my_shortage","overdue_tasks","calendar","desk_actions","actions","quick")
            chart("desk_composition","donut")
            chart("grade_distribution","donut")

def prepare(config, finance, by_name):
    c = deepcopy(config)
    name = c["name"]
    layout = ("panorama" if name in {"CEO驾驶舱","CEO驾驶舱工作台"} else
              "erp" if name in SALES else "finance" if name.startswith("财务") else "hub")
    c["desktopLayout"] = layout
    if name == "员工自助工作台":
        c["entryMenuId"] = EMPLOYEE_MENU
    if name == "财务门户" and not any(w["id"] == "pc_finance_metrics" for w in c["widgets"]):
        card = deepcopy(next(w for w in finance["widgets"] if w["id"] == "desk_metrics"))
        card.update(id="pc_finance_metrics", mobileVisible=False, pageId=c["pages"][0]["id"])
        c["widgets"].insert(0, card)
    for w in c["widgets"]:
        if not w.get("desktopVisible", True):
            continue
        key, kind = w["id"], w["type"]
        a = w.setdefault("appearance", {})
        if layout == "panorama" and key in CEO_METRICS:
            a.update(desktopRegion="headline", desktopMetrics=CEO_METRICS[key])
        elif layout == "panorama" and key == "main_customers":
            a["desktopRegion"] = "more"
        elif c.get("contentStyle") == "desk":
            if a.get("overviewRegion") == "headline":
                a["desktopRegion"] = "headline"
            elif kind in {"trend","ranking","composition"} and key not in {"desk_composition","workspace_mix","overview_performance_mix"}:
                a["desktopRegion"] = "analysis"
            elif kind in {"apps","links","work","calendar"} and a.get("overviewRegion") != "more":
                a["desktopRegion"] = "attention"
            elif key in {"desk_delivery","desk_payables","desk_probation","my_issues","desk_goal","my_followups","desk_workload","desk_stages","main_targets","executive_profit_book"}:
                a["desktopRegion"] = "context"
        if layout == "hub" and a.get("overviewRegion") == "analysis" and kind in {"crmRecords","records"}:
            a["desktopRegion"] = "attention"
        if name == "财务门户" and key in {"calculations","profit","position"}:
            a["desktopRegion"] = "context" if key=="calculations" else "ledger"
    configure_rows(c,by_name)
    return c

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--apply",action="store_true")
    args=parser.parse_args()
    session=login("admin")
    def request(method,path,payload=None):
        r=call(session,method,"/api/admin/portals"+path,**({"json":payload} if payload is not None else {}))
        if r.status_code!=200:
            raise RuntimeError(f"{method} {path} {r.status_code} {r.text[:280]}")
        return r.json()
    active={row["id"]:request("GET","/"+row["id"]) for row in request("GET","?pageSize=100")["items"] if row["enabled"] and row["published_version"]}
    assert active[COMPANY]["configuration"]["name"]=="公司门户"
    finance=next(d["configuration"] for d in active.values() if d["configuration"]["name"]=="财务管理 · 移动工作台")
    published={str(r["id"]):r["configuration"] for r in rows("SELECT t.id,r.configuration FROM portal_template t JOIN portal_release r ON r.template_id=t.id AND r.version=t.published_version")}
    RECEIPTS.mkdir(exist_ok=True)
    for pid,d in active.items():
        if pid==COMPANY:continue
        path="/"+pid
        cfg=d["configuration"]
        release=published[pid]
        if isinstance(release,str):release=json.loads(release)
        target=prepare(cfg,finance,{doc["configuration"]["name"]:doc["configuration"] for doc in active.values()})
        receipt=RECEIPTS/(pid+".json")
        previous=json.loads(receipt.read_text("utf8")) if receipt.exists() else {}
        if cfg!=release and (cfg!=previous.get("target") or d["publishedVersion"]!=previous["before"]["publishedVersion"]):
            raise RuntimeError("检测到其他未发布草稿："+cfg["name"])
        if cfg==target and cfg==release:continue
        if args.apply:
            if target!=cfg:
                receipt.write_text(json.dumps({"before":d,"target":target},ensure_ascii=False),"utf8")
                d=request("PUT",path,{"version":d["version"],"configuration":target})
                if d["configuration"]!=target:raise RuntimeError("保存时配置发生变化："+cfg["name"])
            release=request("POST",path+"/publish",{"version":d["version"]})
            print(cfg["name"],target["desktopLayout"],"V"+str(release["publishedVersion"]),flush=True)
        else:print(cfg["name"],target["desktopLayout"])
    assert active[COMPANY]==request("GET","/"+COMPANY)

if __name__=="__main__":
    main()
