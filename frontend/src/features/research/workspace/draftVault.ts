let vault: Promise<IDBDatabase> | undefined

function database() {
  if (!vault) vault = new Promise((resolve, reject) => {
    const request = indexedDB.open('synsport-editor-recovery', 1)
    request.onupgradeneeded = () => request.result.createObjectStore('entries')
    request.onsuccess = () => resolve(request.result)
    request.onerror = () => reject(request.error)
  })
  return vault
}

async function transaction<T>(mode: IDBTransactionMode, work: (entries: IDBObjectStore) => IDBRequest<T>) {
  const opened = await database()
  return new Promise<T>((resolve, reject) => {
    const operation = opened.transaction('entries', mode)
    const request = work(operation.objectStore('entries'))
    operation.oncomplete = () => resolve(request.result)
    operation.onerror = () => reject(operation.error)
    operation.onabort = () => reject(operation.error)
  })
}

export function readVault<T>(key: string) {
  return transaction('readonly', entries => entries.get(key) as IDBRequest<T | undefined>)
}

export function saveVault(key: string, data: string | File) {
  return transaction('readwrite', entries => entries.put(data, key))
}

export function removeVault(key: string) {
  return transaction('readwrite', entries => entries.delete(key))
}

export async function readVaultEntries<T>(prefix: string) {
  const range = IDBKeyRange.bound(prefix, prefix + '\uffff')
  const keys = await transaction('readonly', entries => entries.getAllKeys(range))
  const snapshots = keys.map(String).filter(key => !key.includes('/file/'))
  const values = await Promise.all(snapshots.map(key => readVault<T>(key)))
  return new Map(snapshots.flatMap((key, index) => values[index] === undefined ? [] : [[key, values[index]!]]))
}

export async function removeVaultPrefix(prefix: string) {
  const range = IDBKeyRange.bound(prefix, prefix + '\uffff')
  const keys = await transaction('readonly', entries => entries.getAllKeys(range))
  await Promise.all(keys.map(key => removeVault(String(key))))
}
