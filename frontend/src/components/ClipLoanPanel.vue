<template>
  <aside class="clip-panel" data-testid="clip-panel">
    <div class="panel-head">
      <div>
        <h3>片段借阅权限</h3>
        <p class="page-desc">
          技艺图谱按教学片段借阅凭证发放课程可播放段落；限阅片段只给本班现场，公开教材只收工序解说。
        </p>
      </div>
      <button class="link" type="button" @click="collapsed = !collapsed">
        {{ collapsed ? '展开' : '收起' }}
      </button>
    </div>

    <div v-if="!collapsed" class="clip-body">
      <div class="clip-grid">
        <section class="clip-card">
          <h4>本资源片段</h4>
          <table class="data-table">
            <thead>
              <tr><th>片段号</th><th>内容</th><th>播放范围</th><th>时长</th></tr>
            </thead>
            <tbody>
              <tr v-for="clip in clips" :key="clip.片段编号">
                <td>{{ clip.片段编号 }}</td>
                <td>{{ clip.内容说明 }}</td>
                <td>
                  <span class="scope-tag" :data-scope="clip.播放范围">{{ clip.播放范围 }}</span>
                </td>
                <td>{{ clip.时长 || '—' }}</td>
              </tr>
              <tr v-if="!clips.length">
                <td colspan="4" class="empty-state">该资源尚未拆分片段</td>
              </tr>
            </tbody>
          </table>
        </section>

        <section class="clip-card">
          <h4>教学片段借阅凭证</h4>
          <label class="clip-field">
            <span>选择借阅号</span>
            <select v-model="selectedLoanNo">
              <option v-for="loan in loans" :key="loan.借阅号" :value="loan.借阅号">
                {{ loan.借阅号 }} · {{ loan.班级 }} · {{ loan.状态 }}
              </option>
            </select>
          </label>
          <div v-if="selectedLoan" class="clip-summary">
            <span>课次：{{ selectedLoan.课次 }}</span>
            <span>限阅主持：{{ selectedLoan.当前限阅主持教员 }}</span>
            <span>获授权：{{ selectedLoan.获授权教员.join('、') }}</span>
            <span>状态：{{ selectedLoan.状态 }}</span>
          </div>
          <div class="page-actions">
            <button class="btn" type="button" :disabled="busy" @click="doAccept">受理凭证</button>
            <button class="btn accent" type="button" :disabled="busy" @click="doIssue">技艺图谱发放</button>
            <button class="btn" type="button" :disabled="busy" @click="doTextbook">查看公开教材</button>
          </div>
        </section>

        <section class="clip-card">
          <h4>播放与改派</h4>
          <label class="clip-field">
            <span>片段</span>
            <select v-model="playForm.clipNo">
              <option v-for="clip in issuedClips" :key="clip.片段编号" :value="clip.片段编号">
                {{ clip.片段编号 }} · {{ clip.播放范围 }}
              </option>
            </select>
          </label>
          <label class="clip-field">
            <span>教员</span>
            <input v-model="playForm.teacher" placeholder="本班获授权教员" />
          </label>
          <label class="clip-field">
            <span>班级</span>
            <input v-model="playForm.className" placeholder="本班班级" />
          </label>
          <label class="clip-field">
            <span>播放方式</span>
            <select v-model="playForm.mode">
              <option value="现场">现场</option>
              <option value="公开教材">公开教材</option>
            </select>
          </label>
          <div class="page-actions">
            <button class="btn primary" type="button" :disabled="busy" @click="doPlay">申请播放</button>
            <button class="btn" type="button" :disabled="busy" @click="doReview">独立查阅限阅段</button>
          </div>
          <label class="clip-field">
            <span>改派给（获授权教员）</span>
            <input v-model="reassignTo" placeholder="另一名获授权教员" />
          </label>
          <button class="btn" type="button" :disabled="busy" @click="doReassign">资料员更正改派</button>
        </section>
      </div>

      <p v-if="notice" class="clip-notice" :data-ok="noticeOk">{{ notice }}</p>

      <section v-if="receipts.length" class="clip-card">
        <h4>播放回执</h4>
        <table class="data-table">
          <thead>
            <tr><th>回执号</th><th>片段号</th><th>播放教员</th><th>播放方式</th><th>当时许可范围</th></tr>
          </thead>
          <tbody>
            <tr v-for="row in receipts" :key="row.回执号">
              <td>
                <button class="link" type="button" @click="doVerify(row.回执号)">{{ row.回执号 }}</button>
              </td>
              <td>{{ row.片段编号 }}</td>
              <td>{{ row.播放教员 }}</td>
              <td>{{ row.播放方式 }}</td>
              <td>{{ row.许可快照.片段播放范围 }}</td>
            </tr>
          </tbody>
        </table>
      </section>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import {
  acceptLoan,
  issueSegments,
  listClips,
  listLoans,
  listReceipts,
  loadPublicTextbook,
  playClip,
  reassignTeacher,
  reviewClosedClips,
  verifyReceipt,
  type Clip,
  type Loan,
  type Receipt,
} from '@/domain/clipLoan'

const props = defineProps<{ digitizationId: number; skillCardId: number }>()

const collapsed = ref(false)
const busy = ref(false)
const clips = ref<Clip[]>([])
const loans = ref<Loan[]>([])
const receipts = ref<Receipt[]>([])
const selectedLoanNo = ref('')
const issuedClips = ref<Clip[]>([])
const reassignTo = ref('')
const notice = ref('')
const noticeOk = ref(true)
const playForm = ref({ teacher: '', className: '', clipNo: '', mode: '现场' })

const selectedLoan = computed(() =>
  loans.value.find((loan) => loan.借阅号 === selectedLoanNo.value),
)

async function refresh() {
  try {
    const allClips = await listClips()
    clips.value = props.digitizationId
      ? allClips.filter((clip) => clip.所属资源ID === props.digitizationId)
      : allClips.filter((clip) => clip.技艺ID === props.skillCardId)
    const allLoans = await listLoans()
    loans.value = allLoans.filter((loan) => loan.技艺ID === props.skillCardId)
    if (!loans.value.some((loan) => loan.借阅号 === selectedLoanNo.value)) {
      selectedLoanNo.value = loans.value[0]?.借阅号 ?? ''
    }
    receipts.value = await listReceipts(selectedLoanNo.value || undefined)
  } catch (error) {
    notice.value = error instanceof Error ? error.message : '片段台账读取失败'
    noticeOk.value = false
  }
}

function say(message: string, ok = true) {
  notice.value = message
  noticeOk.value = ok
}

async function guard(task: () => Promise<void>) {
  busy.value = true
  try {
    await task()
    await refresh()
  } catch (error) {
    say(error instanceof Error ? error.message : '操作被拒绝', false)
  } finally {
    busy.value = false
  }
}

function doAccept() {
  void guard(async () => {
    await acceptLoan(selectedLoanNo.value)
    say('凭证已受理')
  })
}

function doIssue() {
  void guard(async () => {
    const rows = await issueSegments(selectedLoanNo.value)
    issuedClips.value = rows
    if (!playForm.value.clipNo && rows.length) playForm.value.clipNo = rows[0].片段编号
    say(`技艺图谱已发放 ${rows.length} 个片段`)
  })
}

function doPlay() {
  void guard(async () => {
    const result = await playClip(selectedLoanNo.value, {
      teacher: playForm.value.teacher,
      class_name: playForm.value.className,
      clip_no: playForm.value.clipNo,
      mode: playForm.value.mode,
    })
    say(result.message)
  })
}

function doReassign() {
  void guard(async () => {
    const result = await reassignTeacher(
      selectedLoanNo.value, reassignTo.value, '资料员更正限阅主持教员')
    say(result.message)
  })
}

function doTextbook() {
  void guard(async () => {
    const result = await loadPublicTextbook(selectedLoanNo.value)
    say(result.message)
  })
}

function doReview() {
  void guard(async () => {
    const result = await reviewClosedClips(selectedLoanNo.value, playForm.value.className)
    say(result.message)
  })
}

function doVerify(receiptNo: string) {
  void guard(async () => {
    const result = await verifyReceipt(receiptNo)
    say(result.message)
  })
}

onMounted(refresh)
</script>

<style scoped>
.clip-panel { margin-top: 16px; border: 1px solid var(--brand); border-radius: 8px; background: #f7faff; padding: 16px; }
.clip-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 12px; }
.clip-card { background: #fff; border: 1px solid var(--border); border-radius: 8px; padding: 12px; }
.clip-card h4 { margin: 0 0 8px; font-size: 14px; }
.clip-field { display: block; margin-bottom: 8px; }
.clip-field span { display: block; font-size: 12px; color: var(--muted); margin-bottom: 4px; }
.clip-field input, .clip-field select { width: 100%; padding: 6px 8px; border: 1px solid var(--border); border-radius: 6px; }
.clip-summary { display: flex; flex-wrap: wrap; gap: 8px; font-size: 12px; color: var(--muted); margin-bottom: 8px; }
.scope-tag { font-size: 11px; padding: 2px 8px; border-radius: 10px; background: #e5e7eb; }
.scope-tag[data-scope='公开'] { background: #dcfce7; color: #166534; }
.scope-tag[data-scope='本班现场'] { background: #fee2e2; color: #991b1b; }
.clip-notice { font-size: 13px; margin: 10px 0; color: #b42318; }
.clip-notice[data-ok='true'] { color: #166534; }
</style>
