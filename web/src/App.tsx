import { Alert, Box, Group, Loader, Slider, Stack, Text, Title } from '@mantine/core'
import { useEffect, useState } from 'react'

import boundariesUrl from '../../data/boundaries/us-bas.geojson?url'
import { type Baseload, type Boundaries, topGrowing } from './baseload'
import { BaseloadMap, Legend } from './BaseloadMap'
import { TopGrowing } from './TopGrowing'

interface MapData {
  rows: Baseload[]
  boundaries: Boundaries
  years: number[]
}

async function getJson<T>(url: string, signal: AbortSignal): Promise<T> {
  const response = await fetch(url, { signal })
  if (!response.ok) {
    throw new Error(`GET ${url} failed: ${response.status}`)
  }
  return response.json() as Promise<T>
}

const TOP_COUNT = 10

// The current year's data runs only through today, so its p10 isn't a full year.
const currentYear = new Date().getUTCFullYear()

export default function App() {
  const [data, setData] = useState<MapData | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [year, setYear] = useState(0)
  // The BA whose row the mouse is over in the top-10 list, outlined on the map.
  const [highlightedCode, setHighlightedCode] = useState<string | null>(null)

  const top = data ? topGrowing(data.rows, year, TOP_COUNT) : []

  useEffect(() => {
    const controller = new AbortController()
    Promise.all([
      getJson<Baseload[]>('/api/baseload', controller.signal),
      getJson<Boundaries>(boundariesUrl, controller.signal),
    ])
      .then(([rows, boundaries]) => {
        // Skip years with no indexed BA, like the one-hour 2018 from the first hour-ending period.
        const indexed = rows.filter((row) => row.index !== null)
        const years = [...new Set(indexed.map((row) => row.year))].sort((a, b) => a - b)
        setData({ rows, boundaries, years })
        setYear(years.at(-1) ?? 0)
      })
      .catch((err: unknown) => {
        if (!controller.signal.aborted) {
          setError(err instanceof Error ? err.message : String(err))
        }
      })
    return () => controller.abort()
  }, [])

  return (
    <Stack h="100vh" p="md" gap="sm">
      <Title order={1} size="h3">
        U.S. baseload growth by balancing authority
      </Title>
      <Text size="sm" c="dimmed">
        Baseload is the 10th percentile of a BA's hourly demand in a year (EIA-930), indexed so its
        first full year is 100. Not weather-normalized, and it counts all load, not only data
        centers.
      </Text>
      {error && (
        <Alert color="red" title="Could not load data">
          {error}
        </Alert>
      )}
      {!data && !error && <Loader />}
      {data && data.years.length === 0 && <Text>No baseload data yet. Run the ingest job.</Text>}
      {data && data.years.length > 0 && (
        <>
          <Group flex={1} align="stretch" wrap="nowrap">
            <Box flex={1}>
              <BaseloadMap
                boundaries={data.boundaries}
                rows={data.rows}
                year={year}
                topCodes={top.map((row) => row.code)}
                highlightedCode={highlightedCode}
              />
            </Box>
            <Box w={320}>
              <TopGrowing top={top} year={year} onHover={setHighlightedCode} />
            </Box>
          </Group>
          <Group justify="space-between" align="center">
            <Slider
              flex={1}
              maw={600}
              min={data.years[0]}
              max={data.years.at(-1)}
              value={year}
              onChange={setYear}
              marks={data.years.map((y) => ({
                value: y,
                label: y === currentYear ? `${y} (partial)` : String(y),
              }))}
              label={null}
              aria-label="Year"
              mb="lg"
            />
            <Legend />
          </Group>
        </>
      )}
    </Stack>
  )
}
