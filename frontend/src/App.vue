<script setup>
import Dashboard from './components/Dashboard.vue'
import Login from './components/Login.vue'

const isDashboardPath = window.location.pathname === '/dashboard'
</script>

<template>
  <Dashboard v-if="isDashboardPath" />
  <Login v-else />
</template>
