<template>
  <section class="page" data-testid="clip-loans-page">
    <header class="page-head">
      <div>
        <h2>片段借阅权限</h2>
        <p class="page-desc">
          教学片段借阅凭证决定哪个班、哪位教员、哪一次课能播放哪些段落；播放回执冻结当时的许可范围。
        </p>
      </div>
      <div class="page-actions">
        <button class="btn" type="button" :disabled="busy" @click="reload">刷新台账</button>
      </div>
    </header>

    <div class="stat-row">
      <article v-for="item in stats" :key="item.label" class="stat-card">
        <span class="stat-label">{{ item.label }}</span>
        <strong class="stat-value">{{ item.value }}</strong>
      </article>
    </div>

    <p v-if="notice" class="notice" :data-ok="noticeOk">{{ notice }}</p>

    <h3 class="section-title">教学片段借阅凭证</h3>
    <table class="data-table">
      <thead>
        <tr>
          <th>借阅号</th><th>班级</th><th>课次</th><th>当前限阅主持</th>
          <th>获授权教员</th><th>许可范围</th><th>状态</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="loan in loans" :key="loan.借阅号" :data-testid="`loan-${loan.借阅号}`">
          <td>{{ loan.借阅号 }}</td>
          <td>{{ loan.班级 }}</td>
          <td>{{ loan.课次 }}</td>
          <td>{{ loan.当前限阅主持教员 }}</td>
          <td>{{ loan.获授权教员.join('、') }}</td>
          <td>{{ loan.许可范围 }}</td>
          <td>{{ loan.状态 }}</td>
        </tr>
      </tbody>
    </table>

    <h3 class="section-title">限阅与公开片段</h3>
    <table class="data-table">
      <thead>
        <tr><th>片段号</th><th>所属资源</th><th>技艺</th><th>内容</th><th>播放范围</th></tr>
      </thead>
      <tbody>
        <tr v-for="clip in clips" :key="clip.片段编号">
          <td>{{ clip.片段编号 }}</td>
          <td>{{ clip.资源登记编号 }}</td>
          <td>{{ clip.技艺名称 || clip.技艺ID }}</td>
          <td>{{ clip.内容说明 }}</td>
          <td><span class="scope-tag" :data-scope="clip.播放范围">{{ clip.播放范围 }}</span></td>
        </tr>
      </tbody>
    </table>

    <h3 class="section-title">播放回执与核对</h3>
    <table class="data-table">
      <thead>
        <tr>
          <th>回执号</th><th>借阅号</th><th>课次</th><th>片段号</th>
          <th>播放教员</th><th>播放方式</th><th>核对</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="receipt in receipts" :key="receipt.回执号">
          <td>{{ receipt.回执号 }}</td>
          <td>{{ receipt.借阅号 }}</td>
          <td>{{ receipt.课次 }}</td>
          <td>{{ receipt.片段编号 }}</td>
          <td>{{ receipt.播放教员 }}</td>
          <td>{{ receipt.播放方式 }}</td>
          <td>
            <button class="link" type="button" @click="verify(receipt.回执号)">重新打开回执</button>
          </td>
        </tr>
        <tr v-if="!receipts.length">
          <td colspan="7" class="empty-state">暂无播放回执</td>
        </tr>
      </tbody>
    </table>

    <aside v-if="verification" class="verify-box" data-testid="verification">
      <div class="panel-head">
        <h3>回执核对结果</h3>
        <button class="link" type="button" @click="verification = null">收起</button>
      </div>
      <dl class="verify-grid">
        <div v-for="(value, key) in verification" :key="String(key)">
          <dt>{{ key }}</dt>
          <dd>{{ formatValue(value) }}</dd>
        </div>
      </dl>
    </aside>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import {
  listClips,
  listLoans,
  listReceipts,
  verifyReceipt,
  type Clip,
  type Loan,
  type Receipt,
} from '@/domain/clipLoan'

const loans = ref<Loan[]>([])
const clips = ref<Clip[]>([])
const receipts = ref<Receipt[]>([])
const verification = ref<Record<string, unknown> | null>(null)
const notice = ref('')
const noticeOk = ref(true)
const busy = ref(false)

const stats = computed(() => [
  { label: '借阅凭证', value: loans.value.length },
  { label: '限阅片段', value: clips.value.filter((clip) => clip.播放范围 === '本班现场').length },
  { label: '公开片段', value: clips.value.filter((clip) => clip.播放范围 === '公开').length },
  { label: '播放回执', value: receipts.value.length },
])

function formatValue(value: unknown) {
  if (Array.isArray(value)) return value.join('、') || '—'
  return value === null || value === undefined || value === '' ? '—' : String(value)
}

async function reload() {
  busy.value = true
  try {
    loans.value = await listLoans()
    clips.value = await listClips()
    receipts.value = await listReceipts()
    notice.value = ''
  } catch (error) {
    notice.value = error instanceof Error ? error.message : '片段台账读取失败'
    noticeOk.value = false
  } finally {
    busy.value = false
  }
}

async function verify(receiptNo: string) {
  try {
    const result = await verifyReceipt(receiptNo)
    verification.value = result.verification
    notice.value = result.message
    noticeOk.value = true
  } catch (error) {
    notice.value = error instanceof Error ? error.message : '回执核对失败'
    noticeOk.value = false
  }
}

onMounted(reload)
</script>

<style scoped>
.section-title { font-size: 14px; margin: 18px 0 8px; }
.notice { font-size: 13px; color: #b42318; }
.notice[data-ok='true'] { color: #166534; }
.scope-tag { font-size: 11px; padding: 2px 8px; border-radius: 10px; background: #e5e7eb; }
.scope-tag[data-scope='公开'] { background: #dcfce7; color: #166534; }
.scope-tag[data-scope='本班现场'] { background: #fee2e2; color: #991b1b; }
.verify-box { margin-top: 16px; border: 1px solid var(--brand); border-radius: 8px; background: #f0f5ff; padding: 16px; }
.verify-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 8px 16px; margin: 0; }
.verify-grid dt { font-size: 12px; color: var(--muted); }
.verify-grid dd { margin: 0 0 8px; font-size: 13px; }
</style>
