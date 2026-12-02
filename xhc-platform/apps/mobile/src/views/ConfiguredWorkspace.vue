<script setup lang="ts">
import {confirmWorkspace} from "../workspace-confirm"
import ModelWorkspace from "../../../../packages/shared/ModelWorkspace.vue"
</script>
<template><ModelWorkspace :confirm="confirmWorkspace" mobile/></template>
