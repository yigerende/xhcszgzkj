<script setup lang="ts">
import {ref,defineAsyncComponent} from 'vue'

const SyncPlans=defineAsyncComponent(()=>import('../components/SyncPlans.vue'))
import {useAuth} from '../../../../packages/shared/auth'
const auth=useAuth()
const section=ref(auth.can('connectors:read')?'connectors':auth.can('sync:read')?'sync':auth.can('maps:read')?'maps':'external')
import Icon from '../../../../packages/shared/Icon.vue'
import ManagementLink from '../../../../packages/shared/ManagementLink.vue'
import IntegrationReadiness from '../components/IntegrationReadiness.vue'
import MapAddressSettings from '../components/MapAddressSettings.vue'
import ConnectorConsole from '../components/ConnectorConsole.vue'
</script>
<template>
  <div class="ep-page-head"><div><h1>集成与连接</h1></div></div>
  <el-tabs v-model="section" class="integration-tabs"><el-tab-pane v-if="auth.can('connectors:read')" label="接口连接器" name="connectors"/><el-tab-pane v-if="auth.can('sync:read')" label="数据同步计划" name="sync"/><el-tab-pane v-if="auth.can('maps:read')" label="地图与定位" name="maps"/><el-tab-pane label="企业系统接入" name="external"/></el-tabs>
  <ConnectorConsole v-if="section==='connectors'&&auth.can('connectors:read')"/>
  <SyncPlans v-if="section==='sync'&&auth.can('sync:read')"/>
  <MapAddressSettings v-if="section==='maps'&&auth.can('maps:read')"/>
  <template v-if="section==='external'"><IntegrationReadiness v-if="auth.can('connectors:read')||auth.can('feishu:read')"/><section class="panel ep-body-panel" style="margin-bottom:20px">
    <header class="ep-card-head" style="padding:0 0 18px"><h2>飞书协同</h2><ManagementLink to="/feishu">打开飞书管理 →</ManagementLink></header>
    <div class="access-explain">组织架构与人员以本系统为准，单向同步到飞书。角色、菜单、数据权限及安全等级由本系统统一控制。</div>
    <div class="ep-three-columns"><div v-for="item in [{name:'电脑与移动工作入口',icon:'monitor',desc:'自建应用分别配置电脑与移动主页。两端按使用场景设计界面，共用账号、业务与权限；可先使用本系统登录。'},{name:'组织与人员同步',icon:'users',desc:'将本系统的部门、人员及归属变更同步到飞书，保留映射、同步记录与差异。'},{name:'业务消息通知',icon:'bell',desc:'通过应用机器人通知待办与处理结果，点击后进入本系统，按当前权限查看处理。'}]" :key="item.name"><span class="ep-app-icon blue"><Icon :name="item.icon"/></span><h3 style="font-size:14px;margin:15px 0 8px">{{item.name}}</h3><p style="font-size:12px;line-height:1.9;color:#8293aa">{{item.desc}}</p></div></div>
    <p class="muted" style="margin-top:22px;font-size:11px">独立移动门户已支持基础登录、申请与审批；飞书入口仍需配置员工可访问的主页地址、应用可用范围并发布。飞书应用、免登、通讯录关联与同步、消息策略在飞书管理中配置；当前是否就绪以上方实时状态和配置检查为准。</p>
  </section>

  <div class="ep-pending-note" style="margin-top:20px">连接器支持版本化契约与可靠调用任务。飞书配置入口已提供，等待企业应用联调；ERP 与 Agent 实际连接尚未启用。</div>
</template></template>
