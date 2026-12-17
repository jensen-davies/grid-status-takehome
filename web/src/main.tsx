import '@mantine/core/styles.css'
import 'maplibre-gl/dist/maplibre-gl.css'

import { MantineProvider } from '@mantine/core'
import { setWorkerUrl } from 'maplibre-gl'
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import App from './App'

// MapLibre can't find its worker inside a bundle, so Vite builds it and passes its URL.
setWorkerUrl(workerUrl)

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <MantineProvider>
      <App />
    </MantineProvider>
  </StrictMode>,
)
