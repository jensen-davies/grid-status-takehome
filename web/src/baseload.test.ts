import { describe, expect, it } from 'vitest'

import { type Baseload, type Boundaries, boxCenter, joinYear, topGrowing } from './baseload'

const boundaries: Boundaries = {
  type: 'FeatureCollection',
  features: ['PJM', 'ERCO'].map((code) => ({
    type: 'Feature',
    properties: { code },
    geometry: { type: 'MultiPolygon', coordinates: [] },
  })),
}

const pjm2016: Baseload = {
  code: 'PJM',
  name: 'PJM Interconnection, LLC',
  year: 2016,
  baseload_mw: 70000,
  index: 100,
  hours: 8784,
}

describe('joinYear', () => {
  it("adds the year's row to the shape with the same code", () => {
    const pjm2017 = { ...pjm2016, year: 2017, baseload_mw: 71400, index: 102 }

    const joined = joinYear(boundaries, [pjm2016, pjm2017], 2017)

    expect(joined.features[0].properties).toEqual(pjm2017)
  })

  it('keeps only the code for a shape with no row that year', () => {
    const joined = joinYear(boundaries, [pjm2016], 2016)

    expect(joined.features[1].properties).toEqual({ code: 'ERCO' })
  })
})

describe('topGrowing', () => {
  const rows: Baseload[] = [
    { ...pjm2016, code: 'PJM', year: 2017, index: 102 },
    { ...pjm2016, code: 'ERCO', year: 2017, index: 115 },
    { ...pjm2016, code: 'MISO', year: 2017, index: 98 },
    { ...pjm2016, code: 'SWPP', year: 2017, index: null },
    { ...pjm2016, code: 'CISO', year: 2016, index: 200 },
  ]

  it("ranks the year's growing BAs by index, highest first", () => {
    const codes = topGrowing(rows, 2017, 10).map((row) => row.code)

    expect(codes).toEqual(['ERCO', 'PJM'])
  })

  it('returns nothing in the base year, where every index is 100', () => {
    const baseYear = rows.map((row) => ({ ...row, year: 2019, index: 100 }))

    expect(topGrowing(baseYear, 2019, 10)).toEqual([])
  })

  it('returns at most count rows', () => {
    expect(topGrowing(rows, 2017, 1)).toHaveLength(1)
  })
})

describe('boxCenter', () => {
  it('returns the middle of the bounding box across all polygons', () => {
    const center = boxCenter({
      type: 'MultiPolygon',
      coordinates: [
        [[[-100, 30], [-98, 30], [-98, 32], [-100, 30]]],
        [[[-96, 34], [-94, 34], [-94, 36], [-96, 34]]],
      ],
    })

    expect(center).toEqual({ longitude: -97, latitude: 33 })
  })
})
