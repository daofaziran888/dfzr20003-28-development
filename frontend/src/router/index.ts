import { createRouter, createWebHistory } from 'vue-router'

import Overview from '@/views/Overview.vue'
import ClipLoansView from '@/views/ClipLoansView.vue'
import WorkbenchView from '@/views/WorkbenchView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'overview', component: Overview },
    { path: '/clip_loans', name: 'clip-loans', component: ClipLoansView },
    { path: '/:moduleKey', name: 'module', component: WorkbenchView, props: true },
  ],
})

export default router
