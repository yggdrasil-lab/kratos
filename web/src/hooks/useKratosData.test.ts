import { describe, expect, it, vi } from 'vitest'

vi.mock('../db', () => ({
  db: {},
  requestPersistence: vi.fn().mockResolvedValue(undefined),
}))

vi.mock('../outbox', () => ({
  enqueue: vi.fn(),
  flush: vi.fn(),
  pending: vi.fn().mockResolvedValue(0),
}))

import { executeRefreshAll, type RefreshAllDeps } from './useKratosData'

function createDeps(): RefreshAllDeps {
  return {
    refreshCircadianClock: vi.fn(),
    sync: vi.fn().mockResolvedValue(undefined),
    loadBiometrics: vi.fn().mockResolvedValue(undefined),
    loadSessions: vi.fn().mockResolvedValue(undefined),
    loadCatalogue: vi.fn().mockResolvedValue(undefined),
    loadRoutines: vi.fn().mockResolvedValue(undefined),
    clearCaches: vi.fn().mockResolvedValue(1),
  }
}

describe('executeRefreshAll', () => {
  it('skips clearCaches on auto-mount and visibilitychange resume refreshes', async () => {
    const order: string[] = []
    const deps = createDeps()
    deps.sync = vi.fn(async () => {
      order.push('sync')
    })
    deps.loadBiometrics = vi.fn(async () => {
      order.push('biometrics')
    })
    deps.loadSessions = vi.fn(async () => {
      order.push('sessions')
    })
    deps.loadCatalogue = vi.fn(async () => {
      order.push('catalogue')
    })
    deps.loadRoutines = vi.fn(async () => {
      order.push('routines')
    })

    await executeRefreshAll(deps)

    expect(deps.refreshCircadianClock).toHaveBeenCalledTimes(1)
    expect(deps.clearCaches).not.toHaveBeenCalled()
    expect(deps.sync).toHaveBeenCalledTimes(1)
    expect(order[0]).toBe('sync')
    expect(order.slice(1).sort()).toEqual(['biometrics', 'catalogue', 'routines', 'sessions'])
  })

  it('clears browser caches before syncing on explicit manual refresh', async () => {
    const order: string[] = []
    const deps = createDeps()
    deps.clearCaches = vi.fn(async () => {
      order.push('clearCaches')
      return 2
    })
    deps.sync = vi.fn(async () => {
      order.push('sync')
    })
    deps.loadBiometrics = vi.fn(async () => {
      order.push('biometrics')
    })
    deps.loadSessions = vi.fn(async () => {
      order.push('sessions')
    })
    deps.loadCatalogue = vi.fn(async () => {
      order.push('catalogue')
    })
    deps.loadRoutines = vi.fn(async () => {
      order.push('routines')
    })

    await executeRefreshAll(deps, { clearCaches: true })

    expect(deps.refreshCircadianClock).toHaveBeenCalledTimes(1)
    expect(deps.clearCaches).toHaveBeenCalledTimes(1)
    expect(deps.sync).toHaveBeenCalledTimes(1)
    expect(order.slice(0, 2)).toEqual(['clearCaches', 'sync'])
    expect(order.slice(2).sort()).toEqual(['biometrics', 'catalogue', 'routines', 'sessions'])
  })
})
