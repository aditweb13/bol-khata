const CACHE_NAME = 'bolkhata-cache';
const OFFLINE_BANNER = document.createElement('div');
offlineBanner.style.display = 'none';

const offlineBanner = document.createElement('div');
offlineBanner.id = 'offlineBanner';
offlineBanner.style.cssText = 'position: fixed; top: 0; left: 0; width: 100%; background: #b4412a; color: white; padding: 12px; text-align: center; z-index: 1000;';
offlineBanner.innerHTML = '📡 Offline mode - Data will sync when online';
document.body.prepend(offlineBanner);

function checkOnlineStatus() {
  if (!navigator.onLine) {
    offlineBanner.style.display = 'block';
  } else {
    offlineBanner.style.display = 'none';
  }
}

window.addEventListener('online', checkOnlineStatus);
window.addEventListener('offline', checkOnlineStatus);

// Cache the app shell assets
const STATIC_ASSETS = [
  '/',
  '/static/index.html',
  '/static/index.html?cache-bust=' + Date.now()
];

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open('bolkhata-shell')
      .then((cache) => cache.addAll([...STATIC_ASSETS]))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames.map((name) => {
          if (name !== 'bolkhata-shell') {
            return caches.delete(name);
          }
        }
      );
    });
  });
});

self.addEventListener('fetch', (event) => {
  // Skip cross-origin requests and non-GET methods
  if (request.method !== 'GET') {
    return;
  }

  // Skip cross-origin requests (for API calls)
  if (request.url.startsWith('http://') || request.url.startsWith('https://')) {
    // Don't cache cross-origin requests
    return;
  }

  event.respondWith(
    caches.match(request).then((response) => {
      if (response) {
        return response;
      }
      return fetch(request).then((networkResponse) => {
        // Don't cache error responses
        if (!response.ok) {
          return networkResponse;
        }
        const responseClone = networkResponse.clone();
        caches.open('bolkhata-shell').then((cache) => {
          cache.put(request, responseClone);
        });
        return networkResponse;
      });
    });
  });
});

// Background sync for offline entries
self.addEventListener('sync', (event) => {
  if (event.tag === 'sync-entries') {
    event.waitUntil(syncPendingEntries());
  });
}

async function syncPendingEntries() {
  const db = await openIndexedDB();
  const entries = await getPendingEntries(db);

  for (const entry of entries) {
    try {
      const response = await fetch('/api/entries', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          name: entry.name,
          kind: entry.kind,
          amount: entry.amount,
          items: entry.items,
          clientId: entry.clientId,
        }),
      });

      if (res.ok) {
        await deleteEntryFromDB(db, entry.id);
      }
    } catch (error) {
      console.error('Sync failed for entry:', entry.id, error);
    }
  }

  // Delete the indexedDB database after all entries are synced
  await indexedDB.deleteDatabase('BolKhataDB');
}

// Helper functions
function openOfflineDB() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open('BolKhataDB', 1);
    request.onsuccess = (event) => {
      resolve(event.target.result);
    };
    request.onerror = () => reject(request.error);
  });
}

function getPendingEntries(db) {
  return new Promise((resolve, reject) => {
    const transaction = indexedDB.open('BolKhataDB');
    transaction.onerror = () => reject(request.error);
    transaction.onsuccess = () => {
      const db = event.target.result;
      const store = db.transaction('pendingEntries').objectStore('pendingEntries');
      const request = store.getAll();
      request.onsuccess = () => {
        resolve(request.result);
      };
    });
  });
}

// Visible offline banner
document.addEventListener('online', () => {
  const banner = document.getElementById('offlineBanner');
  if (banner) banner.style.display = 'none';
}

window.addEventListener('offline', () => {
  const banner = document.createElement('div');
  banner.id = 'offlineBanner';
  banner.style.cssText = 'position: fixed; top: 0; left: 0; width: 100%; background: #b4412a; color: white; padding: 12px; text-align: center; z-index: 1000;';
  banner.innerHTML = '📡 Offline mode - Data will sync when online';
  document.body.prepend(banner);
});
EOF
" > /dev/null 2>&1