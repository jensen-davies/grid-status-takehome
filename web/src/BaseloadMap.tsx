import { Group, Text } from '@mantine/core'
import { Layer, Map, type MapLayerMouseEvent, Popup, Source } from '@vis.gl/react-maplibre'
import type { ExpressionSpecification, StyleSpecification } from 'maplibre-gl'
import { useMemo, useState } from 'react'

import {
  type Baseload,
  type Boundaries,
  boxCenter,
  joinYear,
  type RegionProperties,
} from './baseload'

// Diverging scale: shrinking baseload is blue, growing is red, flat (100) is gray.
const SHRINKING = '#257de0'
const FLAT = '#efefef'
const GROWING = '#ec4647'
const NO_INDEX = '#bdbdbd'
const INDEX_LOW = 80
const INDEX_HIGH = 120

const fillColor: ExpressionSpecification = [
  'case',
  ['==', ['typeof', ['get', 'index']], 'number'],
  ['interpolate', ['linear'], ['get', 'index'],
    INDEX_LOW, SHRINKING,
    100, FLAT,
    INDEX_HIGH, GROWING],
  NO_INDEX,
]

// No basemap: the BA shapes are the whole map, so no tile service or token.
const mapStyle: StyleSpecification = {
  version: 8,
  sources: {},
  layers: [{ id: 'background', type: 'background', paint: { 'background-color': '#ffffff' } }],
}

const BOUNDARIES_SOURCE = 'https://github.com/electricitymaps/electricitymaps-contrib'
const ATTRIBUTION = `Boundaries: <a href="${BOUNDARIES_SOURCE}">Electricity Maps</a> (AGPL-3.0)`

const FILL_LAYER_ID = 'regions-fill'

const mwFormat = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 })

interface Hover {
  longitude: number
  latitude: number
  code: string
}

interface BaseloadMapProps {
  boundaries: Boundaries
  rows: Baseload[]
  year: number
  /** BAs in the top-10 list, outlined thinly. */
  topCodes: string[]
  /** The BA hovered in the list: outlined in bold, with its tooltip shown. */
  highlightedCode: string | null
}

export function BaseloadMap({
  boundaries,
  rows,
  year,
  topCodes,
  highlightedCode,
}: BaseloadMapProps) {
  const regions = useMemo(() => joinYear(boundaries, rows, year), [boundaries, rows, year])
  const [hover, setHover] = useState<Hover | null>(null)
  // Show the BA under the mouse, or else the one hovered in the list.
  const tooltipCode = hover?.code ?? highlightedCode
  // Look the BA up in this year's data, so the tooltip follows the slider.
  const tooltipRegion = regions.features.find((f) => f.properties.code === tooltipCode)
  // Anchor the tooltip at the mouse, or at the center of the list BA's shape.
  const anchor = hover ?? (tooltipRegion && boxCenter(tooltipRegion.geometry))

  function handleMouseMove(event: MapLayerMouseEvent) {
    const feature = event.features?.[0]
    setHover(
      feature
        ? {
            longitude: event.lngLat.lng,
            latitude: event.lngLat.lat,
            code: feature.properties.code,
          }
        : null,
    )
  }

  return (
    <Map
      initialViewState={{ bounds: [[-125, 24], [-66.5, 49.5]] }}
      mapStyle={mapStyle}
      attributionControl={{ customAttribution: ATTRIBUTION }}
      interactiveLayerIds={[FILL_LAYER_ID]}
      onMouseMove={handleMouseMove}
      onMouseLeave={() => setHover(null)}
    >
      <Source id="regions" type="geojson" data={regions}>
        <Layer id={FILL_LAYER_ID} type="fill" paint={{ 'fill-color': fillColor }} />
        <Layer
          id="regions-border"
          type="line"
          paint={{ 'line-color': '#ffffff', 'line-width': 1 }}
        />
        <Layer
          id="regions-top"
          type="line"
          filter={['in', ['get', 'code'], ['literal', topCodes]]}
          paint={{ 'line-color': '#000000', 'line-width': 1 }}
        />
        <Layer
          id="regions-highlight"
          type="line"
          filter={['==', ['get', 'code'], highlightedCode ?? '']}
          paint={{ 'line-color': '#000000', 'line-width': 2.5 }}
        />
      </Source>
      {anchor && tooltipRegion && (
        <Popup
          longitude={anchor.longitude}
          latitude={anchor.latitude}
          closeButton={false}
          offset={12}
        >
          <RegionTooltip region={tooltipRegion.properties} year={year} />
        </Popup>
      )}
    </Map>
  )
}

function RegionTooltip({ region, year }: { region: RegionProperties; year: number }) {
  return (
    <>
      <Text fw={600} size="sm">
        {region.name ?? region.code} ({year})
      </Text>
      {region.baseload_mw === undefined ? (
        <Text size="sm">No data</Text>
      ) : (
        <>
          <Text size="sm">
            Index: {region.index == null ? 'none (before base year)' : Math.round(region.index)}
          </Text>
          <Text size="sm">Baseload: {mwFormat.format(region.baseload_mw)} MW</Text>
        </>
      )}
    </>
  )
}

export function Legend() {
  return (
    <Group gap="lg">
      <Group gap={6}>
        <Text size="xs">≤ {INDEX_LOW}</Text>
        <div
          style={{
            width: 160,
            height: 10,
            background: `linear-gradient(to right, ${SHRINKING}, ${FLAT}, ${GROWING})`,
          }}
        />
        <Text size="xs">≥ {INDEX_HIGH}</Text>
      </Group>
      <Group gap={6}>
        <div style={{ width: 10, height: 10, background: NO_INDEX }} />
        <Text size="xs">No index</Text>
      </Group>
    </Group>
  )
}
