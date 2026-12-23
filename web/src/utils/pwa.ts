import { useEffect } from 'react'
import {
  SW_UPDATE_POLL_INTERVAL_MS,
  unregisterStaleServiceWorkers,
  usePwaUpdate as useSharedPwaUpdate,
  type UsePwaUpdateResult,
} from '@yggdrasil-lab/ui'

export { SW_UPDATE_POLL_INTERVAL_MS, unregisterStaleServiceWorkers }
export type { UsePwaUpdateResult }

/**
 * Kratos PWA update hook that passively cleans up stale service workers on mount
 * without registering self-destroying sw.js (avoiding client.navigate() double reloads),
 * while preserving the shared @yggdrasil-lab/ui UsePwaUpdateResult contract.
 */
export function usePwaUpdate(): UsePwaUpdateResult {
  useEffect(() => {
    void unregisterStaleServiceWorkers((error) => {
      console.error('Stale service worker unregister error:', error)
    })
  }, [])

  return useSharedPwaUpdate()
}
