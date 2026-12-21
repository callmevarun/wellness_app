import { Component } from 'react'
import type { ErrorInfo, ReactNode } from 'react'
import { text } from '../strings'
import Icon from './Icon.tsx'

interface Props {
  children: ReactNode
  resetKey?: string // when this changes (for example the page address), a failed boundary tries again
}
interface State { failed: boolean }

// A safety net. If any component inside throws while drawing, show a friendly message instead of a blank white screen.
// (It cannot catch mistakes inside click handlers or requests: those already show their own error messages.)
export default class ErrorBoundary extends Component<Props, State> {
  state: State = { failed: false }

  static getDerivedStateFromError(): State { // React calls this when a child throws
    return { failed: true }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('A screen crashed:', error, info.componentStack) // so the developer can find it in the browser console
  }

  componentDidUpdate(previous: Props) {
    if (this.state.failed && previous.resetKey !== this.props.resetKey) this.setState({ failed: false }) // moving to another page clears the failure
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <div className="error-block card stack" role="alert">
        <span className="alert-icon alert-icon-danger"><Icon name="triangle-alert" size={20} /></span>
        <strong>{text.crashTitle}</strong>
        <p className="muted">{text.crashHint}</p>
        <div className="row">
          <button className="btn btn-primary" onClick={() => window.location.reload()}>{text.reloadPage}</button>
          <a className="btn btn-secondary" href="/">{text.goHome}</a> {/* a plain link: it still works if the router itself is what broke */}
        </div>
      </div>
    )
  }
}