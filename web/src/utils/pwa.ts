import { useEffect } from 'react'
import {
  SW_UPDATE_POLL_INTERVAL_MS,
  usePwaUpdate as useSharedPwaUpdate,
  type UsePwaUpdateResult,
} from '@yggdrasil-lab/ui'

export { SW_UPDATE_POLL_INTERVAL_MS }
export type { UsePwaUpdateResult }

/**
 * Passively unregisters any stale service worker registrations without registering
 * a new worker or wiping CacheStorage on mount.
 */
export async function unregisterStaleServiceWorkers(): Promise<number> {
  if (
    typeof navigator === 'undefined' ||
    !('serviceWorker' in navigator) ||
    typeof navigator.serviceWorker?.getRegistrations !== 'function'
  ) {
    return 0
  }
  const regs = await navigator.serviceWorker.getRegistrations()
  const results = await Promise.allSettled(regs.map((reg) => reg.unregister()))
  for (const res of results) {
    if (res.status === 'rejected') {
      console.error('Stale service worker unregister rejected:', res.reason)
    }
  }
  return results.filter((res) => res.status === 'fulfilled' && res.value === true).length
}

/**
 * Kratos PWA update hook that passively cleans up stale service workers on mount
 * without registering self-destroying sw.js (avoiding client.navigate() double reloads),
 * while preserving the shared @yggdrasil-lab/ui UsePwaUpdateResult contract.
 */
export function usePwaUpdate(): UsePwaUpdateResult {
  useEffect(() => {
    void unregisterStaleServiceWorkers().catch((error) => {
      console.error('Stale service worker unregister error:', error)
    })
  }, [])

  return useSharedPwaUpdate()
}
