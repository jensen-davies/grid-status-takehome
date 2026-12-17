import type { FeatureCollection, Geometry } from 'geojson'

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
export type Boundaries = FeatureCollection<Geometry, { code: string }>

/** Map shape properties: the code, plus that year's row if the BA has one. */
export type RegionProperties = { code: string } & Partial<Baseload>

/** Joins one year's rows onto the BA shapes by EIA code. */
export function joinYear(
  boundaries: Boundaries,
  rows: Baseload[],
  year: number,
): FeatureCollection<Geometry, RegionProperties> {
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
