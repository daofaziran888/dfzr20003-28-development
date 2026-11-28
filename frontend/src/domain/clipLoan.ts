/** 片段借阅权限的数据契约与请求封装：与后端 /api/clips 保持一致。 */

import { request } from '@/api/client'

export type PlayScope = '本班现场' | '公开'
export type LoanStatus = '待受理' | '已受理' | '已结束'

export type Clip = {
  片段编号: string
  所属资源ID: number
  资源登记编号: string
  技艺ID: number
  技艺名称?: string
  内容说明: string
  播放范围: PlayScope
  媒体路径: string
  时长: string
  状态: string
}

export type ReassignRecord = {
  改派时间: string
  原教员: string
  新教员: string
  范围: string[]
  事由: string
  经办人: string
  作废申请: string[]
}

export type Loan = {
  借阅号: string
  课程ID: number
  课程名称: string
  课次: string
  班级: string
  授权教员: string
  当前限阅主持教员: string
  原授权教员: string
  获授权教员: string[]
  技艺ID: number
  技艺名称?: string
  可播放片段: string[]
  许可范围: string
  状态: LoanStatus
  改派记录: ReassignRecord[]
  片段清单: Clip[]
}

export type Receipt = {
  回执号: string
  借阅号: string
  课程名称: string
  课次: string
  片段编号: string
  片段说明: string
  实际媒体: string
  播放教员: string
  班级: string
  播放方式: string
  播放时间: string
  许可快照: {
    允许片段: string[]
    许可范围: string
    片段播放范围: PlayScope
    播放方式: string
  }
}

export type Verdict = {
  申请人: string
  班级: string
  片段编号: string
  ok: boolean
  code?: string
  message: string
  receipt?: Receipt
}

export type ConcurrentResult = {
  ok: boolean
  message: string
  rejected: Verdict[]
  outcomes: Verdict[]
  public_textbook_has_closed: boolean
  public_textbook: {
    published: Clip[]
    excluded: { 片段编号: string; 原因: string }[]
  }
}

export type ApiError = Error & { code?: string }

async function unwrap<T>(response: Response): Promise<T> {
  const payload = await response.json().catch(() => ({}))
  if (!response.ok) {
    const detail = payload.detail
    const message = typeof detail === 'string'
      ? detail
      : detail?.message ?? `接口返回 ${response.status}`
    const error = new Error(message) as ApiError
    error.code = detail?.code
    throw error
  }
  return payload as T
}

function jsonInit(method: string, body?: unknown): RequestInit {
  return {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  }
}

export async function listLoans(): Promise<Loan[]> {
  const response = await request('/api/clips/loans')
  const data = await unwrap<{ loans: Loan[] }>(response)
  return data.loans
}

export async function listReceipts(loanNo?: string): Promise<Receipt[]> {
  const query = loanNo ? `?loan_no=${encodeURIComponent(loanNo)}` : ''
  const response = await request(`/api/clips/receipts${query}`)
  const data = await unwrap<{ receipts: Receipt[] }>(response)
  return data.receipts
}

export async function listClips(): Promise<Clip[]> {
  const response = await request('/api/clips')
  const data = await unwrap<{ clips: Clip[] }>(response)
  return data.clips
}

export async function acceptLoan(loanNo: string): Promise<void> {
  const response = await request(`/api/clips/loans/${loanNo}/accept`, jsonInit('POST'))
  await unwrap(response)
}

export async function issueSegments(loanNo: string): Promise<Clip[]> {
  const response = await request(`/api/clips/loans/${loanNo}/issue`, jsonInit('POST'))
  const data = await unwrap<{ segments: Clip[] }>(response)
  return data.segments
}

export async function reassignTeacher(
  loanNo: string,
  newTeacher: string,
  reason: string,
): Promise<{ message: string; voided_requests: string[] }> {
  const response = await request(
    `/api/clips/loans/${loanNo}/reassign`,
    jsonInit('POST', { new_teacher: newTeacher, reason }),
  )
  return await unwrap(response)
}

export async function playClip(
  loanNo: string,
  body: { teacher: string; class_name: string; clip_no: string; mode: string },
): Promise<{ message: string; receipt: Receipt }> {
  const response = await request(`/api/clips/loans/${loanNo}/play`, jsonInit('POST', body))
  return await unwrap(response)
}

export async function loadPublicTextbook(loanNo: string): Promise<{
  message: string
  published: Clip[]
  excluded: { 片段编号: string; 原因: string }[]
  contains_closed: boolean
}> {
  const response = await request(`/api/clips/loans/${loanNo}/public-textbook`)
  return await unwrap(response)
}

export async function reviewClosedClips(
  loanNo: string,
  className: string,
): Promise<{ message: string; clips: Clip[] }> {
  const response = await request(
    `/api/clips/loans/${loanNo}/review`,
    jsonInit('POST', { class_name: className }),
  )
  return await unwrap(response)
}

export async function verifyReceipt(receiptNo: string): Promise<{
  message: string
  verification: Record<string, unknown>
}> {
  const response = await request(`/api/clips/receipts/${receiptNo}`)
  return await unwrap(response)
}

export async function runConcurrentScenario(
  loanNo: string,
  newTeacher: string,
  applicants: { teacher: string; class_name: string; clip_no: string }[],
): Promise<ConcurrentResult> {
  const response = await request(
    `/api/clips/loans/${loanNo}/concurrent`,
    jsonInit('POST', { new_teacher: newTeacher, applicants }),
  )
  return await unwrap(response)
}
