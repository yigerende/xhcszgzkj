package com.xinhuachao.platform.identity;

import java.util.List;

/** Registered pages, not arbitrary executable routes or external URLs. */
public final class PortalPages {
    private PortalPages() {}
    public record Page(String key,String name,String path,String description) {}
    public static final List<Page> ALL=List.of(
                new Page("crm-overview","销售工作台","/crm/overview","CRM 可挂载业务页面"),
        new Page("crm-customers","客户管理","/crm/customers","CRM 可挂载业务页面"),
        new Page("crm-contacts","联系人","/crm/contacts","CRM 可挂载业务页面"),
        new Page("crm-leads","线索管理","/crm/leads","CRM 可挂载业务页面"),
        new Page("crm-pool","客户公海","/crm/pool","CRM 可挂载业务页面"),
        new Page("crm-opportunities","商机管理","/crm/opportunities","CRM 可挂载业务页面"),
        new Page("crm-activities","跟进与拜访","/crm/activities","CRM 可挂载业务页面"),
        new Page("crm-products","产品与价格","/crm/products","CRM 可挂载业务页面"),
        new Page("crm-quotes","报价管理","/crm/quotes","CRM 可挂载业务页面"),
        new Page("crm-samples","样品与技术协同","/crm/samples","CRM 可挂载业务页面"),
        new Page("crm-contracts","合同管理","/crm/contracts","CRM 可挂载业务页面"),
        new Page("crm-orders","销售订单","/crm/orders","CRM 可挂载业务页面"),
        new Page("crm-receivables","回款计划","/crm/receivables","CRM 可挂载业务页面"),
        new Page("crm-payments","回款登记","/crm/payments","CRM 可挂载业务页面"),
        new Page("crm-invoices","开票申请","/crm/invoices","CRM 可挂载业务页面"),
        new Page("crm-service","售后与客户成功","/crm/service","CRM 可挂载业务页面"),
        new Page("crm-campaigns","市场营销","/crm/campaigns","CRM 可挂载业务页面"),
        new Page("crm-partners","渠道伙伴","/crm/partners","CRM 可挂载业务页面"),
        new Page("crm-registrations","渠道商机报备","/crm/registrations","CRM 可挂载业务页面"),
        new Page("crm-analytics","销售分析","/crm/analytics","CRM 可挂载业务页面"),
        new Page("workspace","栏目首页",null,"展示当前模块下已授权的工作入口，可用于新建业务栏目"),
        new Page("home","我的工作台","/","个人工作门户"),
        new Page("documents","文档中心","/documents","分类、版本、预览与授权业务文档"),
        new Page("notices","公告资讯","/notices","查看授权公告并确认阅读"),
        new Page("calendar","我的日程","/calendar","维护本人工作安排与参与日程"),
        new Page("delegations","审批委托","/delegations","按时间和流程范围配置本人委托"),
        new Page("messages","消息中心","/messages","查看本人工作通知"),
        new Page("requests","我发起的申请","/requests","查询本人申请"),
        new Page("handled","我的已办","/requests/handled","查看本人实际办理的审批记录"),
        new Page("tasks","我的待办","/requests/tasks","处理分配给自己的审批"),
        new Page("start","发起申请","/requests/new","填写并提交业务或基础申请"),
        new Page("applications","应用目录","/applications","现有应用及规划目录"),
        new Page("records","业务台账","/records","已发布表单及本人业务记录"),
        new Page("knowledge","企业知识","/knowledge","知识中心页面，知识库待接入"),
        new Page("assistant","业务助手","/assistant","独立业务助手工作区，运行时待接入")
    );
    public static final List<String> ICONS=loadIcons();
    private static List<String> loadIcons(){
        try(var stream=new org.springframework.core.io.ClassPathResource("ui/icon-catalog.json").getInputStream()){
            var entries=new tools.jackson.databind.ObjectMapper().readValue(stream,List.class);
            return entries.stream().map(x->((java.util.Map<?,?>)x).get("id").toString()).toList();
        }catch(java.io.IOException e){throw new IllegalStateException("Icon catalog unavailable",e);}
    }
}
