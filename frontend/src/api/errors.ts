import { ApiError } from './client'

// Django's validation errors look like {"weight_kg": ["Enter a valid number."]}: one list per field.
function validationLines(error: Error): Record<string, string[]> | null {
  if (!(error instanceof ApiError) || error.status !== 400 || typeof error.data !== 'object' || error.data === null) return null
  const out: Record<string, string[]> = {}
  for (const [field, value] of Object.entries(error.data as Record<string, unknown>)) {
    out[field] = (Array.isArray(value) ? value.flat() : [value]).map(String)
  }
  return out
}

// What is wrong with each field: { weight_kg: ["Enter a valid number."] }. Empty when the failure was not a validation error.
export function fieldErrors(error: Error | null | undefined): Record<string, string[]> {
  return error ? (validationLines(error) ?? {}) : {}
}

// Turns any failed request into a list of lines for the screen. "skip" names the fields that already show their own
// error under the box, so they are not repeated in the list. Others, like 409, rate limit and offline, come through whole.
export function messagesFrom(error: Error, skip: string[] = []): string[] {
  const byField = validationLines(error)
  if (byField) {
    const lines = Object.entries(byField).filter(([field]) => !skip.includes(field)).flatMap(([, messages]) => messages)
    if (lines.length > 0 || skip.length > 0) return lines
  }
  return skip.length > 0 && byField ? [] : [error.message]
}