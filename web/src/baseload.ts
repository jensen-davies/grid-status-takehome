import type { FeatureCollection, MultiPolygon } from 'geojson'

/** One row of the API's GET /baseload response. */
export interface Baseload {
  code: string
  name: string
  year: number
  baseload_mw: number
  index: number | null
  hours: number
}

/** BA shapes from data/boundaries/us-bas.geojson, keyed by EIA code. */
export type Boundaries = FeatureCollection<MultiPolygon, { code: string }>

/** Map shape properties: the code, plus that year's row if the BA has one. */
export type RegionProperties = { code: string } & Partial<Baseload>

/** Joins one year's rows onto the BA shapes by EIA code. */
export function joinYear(
  boundaries: Boundaries,
  rows: Baseload[],
  year: number,
): FeatureCollection<MultiPolygon, RegionProperties> {
  const rowsByCode = new Map(
    rows.filter((row) => row.year === year).map((row) => [row.code, row]),
  )
  return {
    type: 'FeatureCollection',
    features: boundaries.features.map((feature) => ({
      ...feature,
      properties: { ...feature.properties, ...rowsByCode.get(feature.properties.code) },
    })),
  }
}

/** A row whose BA has an index that year. */
export type IndexedBaseload = Baseload & { index: number }

/**
 * The year's BAs that grew since their base year (index above 100), highest index first,
 * at most `count` of them. Empty in the base year, where every index is 100.
 */
export function topGrowing(rows: Baseload[], year: number, count: number): IndexedBaseload[] {
  return rows
    .filter((row): row is IndexedBaseload => row.year === year && row.index !== null && row.index > 100)
    .sort((a, b) => b.index - a.index)
    .slice(0, count)
}

/** The center of a shape's bounding box: a point to anchor a tooltip on. */
export function boxCenter(geometry: MultiPolygon): { longitude: number; latitude: number } {
  const points = geometry.coordinates.flat(2)
  const longitudes = points.map(([longitude]) => longitude)
  const latitudes = points.map(([, latitude]) => latitude)
  return {
    longitude: (Math.min(...longitudes) + Math.max(...longitudes)) / 2,
    latitude: (Math.min(...latitudes) + Math.max(...latitudes)) / 2,
  }
}
