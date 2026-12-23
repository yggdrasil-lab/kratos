import { afterEach, describe, expect, it, vi } from 'vitest'
import { unregisterStaleServiceWorkers } from './pwa'

describe('unregisterStaleServiceWorkers', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('unregisters existing service workers without calling register or clearing caches', async () => {
    const unregisterA = vi.fn().mockResolvedValue(true)
    const unregisterB = vi.fn().mockResolvedValue(true)
    const register = vi.fn()
    const getRegistrations = vi.fn().mockResolvedValue([
      { unregister: unregisterA },
      { unregister: unregisterB },
    ])
    const cacheKeys = vi.fn()
    const cacheDelete = vi.fn()

    vi.stubGlobal('navigator', {
      serviceWorker: {
        getRegistrations,
        register,
      },
    })
    vi.stubGlobal('window', {
      caches: {
        keys: cacheKeys,
        delete: cacheDelete,
      },
    })

    const count = await unregisterStaleServiceWorkers()

    expect(count).toBe(2)
    expect(getRegistrations).toHaveBeenCalledTimes(1)
    expect(unregisterA).toHaveBeenCalledTimes(1)
    expect(unregisterB).toHaveBeenCalledTimes(1)
    expect(register).not.toHaveBeenCalled()
    expect(cacheKeys).not.toHaveBeenCalled()
    expect(cacheDelete).not.toHaveBeenCalled()
  })

  it('returns 0 cleanly when serviceWorker or getRegistrations is unavailable', async () => {
    vi.stubGlobal('navigator', {})
    await expect(unregisterStaleServiceWorkers()).resolves.toBe(0)

    vi.stubGlobal('navigator', { serviceWorker: {} })
    await expect(unregisterStaleServiceWorkers()).resolves.toBe(0)
  })
})
