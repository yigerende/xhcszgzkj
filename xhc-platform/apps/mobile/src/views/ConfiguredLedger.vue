<script setup lang="ts">
import {confirmWorkspace} from "../workspace-confirm"
import {defineAsyncComponent} from "vue"
const Legacy=defineAsyncComponent(()=>import("./Records.vue"))
import ModelLedgerEntry from "../../../../packages/shared/ModelLedgerEntry.vue"
</script>
<template><ModelLedgerEntry :confirm="confirmWorkspace" :legacy="Legacy" mobile/></template>
