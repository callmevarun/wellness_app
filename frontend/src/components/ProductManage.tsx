import { useState } from 'react'
import type { FormEvent } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { api } from '../api/client'
import { messagesFrom } from '../api/errors'
import { text } from '../strings'

export interface PackageRow { id: string; original_quantity: string; remaining_quantity: string; purchase_date: string; status: string }

interface Props {
  customerId: string
  assignmentId: string
  status: string
  people: number
  packages: PackageRow[]
}

function PackageCorrection({ pack, refresh }: { pack: PackageRow; refresh: () => Promise<unknown> }) {
  const [open, setOpen] = useState(false)
  const [left, setLeft] = useState(String(Number(pack.remaining_quantity)))
  const [reason, setReason] = useState('')
  const save = useMutation({
    mutationFn: () => api(`/api/inventory/packages/${pack.id}/adjust/`, { method: 'POST', body: { remaining_quantity: left, reason } }),
    onSuccess: async () => { await refresh(); setOpen(false); setReason('') },
  })
  function submit(event: FormEvent) { event.preventDefault(); save.mutate() }

  return (
    <div className="stack">
      <div className="row">
        <span>{text.packState[pack.status === 'UNOPENED' ? 'CLOSED' : 'OPEN']}: {Number(pack.remaining_quantity)} {text.of} {Number(pack.original_quantity)} · {pack.purchase_date}</span>
        {!open && <button className="btn btn-secondary" onClick={() => setOpen(true)}>{text.correctCount}</button>}
      </div>
      {open && (
        <form className="stack" onSubmit={submit}>
          <label className="field">
            {text.reallyLeft}
            <input className="input" inputMode="decimal" required value={left} onChange={(e) => setLeft(e.target.value)} />
          </label>
          <label className="field">
            {text.reason}
            <input className="input" required maxLength={500} value={reason} onChange={(e) => setReason(e.target.value)} />
          </label>
          {save.isError && <div className="error" role="alert">{messagesFrom(save.error).map((m) => <p key={m}>{m}</p>)}</div>}
          <div className="row">
            <button className="btn btn-primary" disabled={save.isPending}>{text.saveCount}</button>
            <button type="button" className="btn btn-secondary" onClick={() => setOpen(false)}>{text.cancel}</button>
          </div>
        </form>
      )}
    </div>
  )
}

export default function ProductManage({ customerId, assignmentId, status, people, packages }: Props) {
  const queryClient = useQueryClient()
  const [sharing, setSharing] = useState(String(people))
  const [confirmComplete, setConfirmComplete] = useState(false)
  const refresh = () => queryClient.invalidateQueries({ queryKey: ['customer-products', customerId] })

  const saveSharing = useMutation({
    mutationFn: () => api(`/api/inventory/customer-products/${assignmentId}/`, { method: 'PATCH', body: { people_sharing: Number(sharing) } }),
    onSuccess: refresh,
  })
  const setStatus = useMutation({
    mutationFn: (next: string) => api(`/api/inventory/customer-products/${assignmentId}/status/`, { method: 'POST', body: { status: next } }),
    onSuccess: async () => { setConfirmComplete(false); await refresh() },
  })
  const error = saveSharing.error ?? setStatus.error

  return (
    <div className="stack">
      {status !== 'COMPLETED' && (
        <div className="row">
          <label className="field">
            {text.peopleSharing}
            <input className="input" type="number" min={1} max={10} value={sharing} onChange={(e) => setSharing(e.target.value)} />
          </label>
          <button className="btn btn-secondary" disabled={saveSharing.isPending || Number(sharing) === people} onClick={() => saveSharing.mutate()}>{text.saveSharing}</button>
        </div>
      )}
      {status !== 'COMPLETED' && (confirmComplete ? (
        <div className="stack">
          <p>{text.removeProductHelp}</p> {/* say exactly what happens before the red button */}
          <div className="row">
            <button className="btn btn-danger" disabled={setStatus.isPending} onClick={() => setStatus.mutate('COMPLETED')}>{text.yesFinish}</button>
            <button className="btn btn-secondary" onClick={() => setConfirmComplete(false)}>{text.cancel}</button>
          </div>
        </div>
      ) : (
        <div className="row">
          {status === 'ACTIVE'
            ? <button className="btn btn-secondary" disabled={setStatus.isPending} onClick={() => setStatus.mutate('PAUSED')}>{text.pause}</button>
            : <button className="btn btn-secondary" disabled={setStatus.isPending} onClick={() => setStatus.mutate('ACTIVE')}>{text.resume}</button>}
          <button className="btn btn-secondary" onClick={() => setConfirmComplete(true)}>{text.finishProduct}</button>
        </div>
      ))}
      {error && <div className="error" role="alert">{messagesFrom(error).map((m) => <p key={m}>{m}</p>)}</div>}
      {packages.map((p) => <PackageCorrection key={p.id} pack={p} refresh={refresh} />)}
    </div>
  )
}