import { useEffect, useState } from 'react'
import { api } from './api'

export function useResource(url, revision = 0) {
  const [state, setState] = useState({ data: null, error: '', loading: true, url: '' })
  useEffect(() => {
    const controller = new AbortController()
    Promise.resolve().then(() => {
      if (!controller.signal.aborted) setState(s => ({ ...s, error: '', loading: true, url }))
    })
    api(url, { signal: controller.signal }).then(data => {
      if (!controller.signal.aborted) setState({ data, error: '', loading: false, url })
    }).catch(error => {
      if (!controller.signal.aborted) setState({ data: null, error: error.message, loading: false, url })
    })
    return () => controller.abort()
  }, [url, revision])
  return { ...state, loading: state.loading || state.url !== url }
}
