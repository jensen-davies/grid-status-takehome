import { describe, expect, it } from 'vitest'

import { type Baseload, type Boundaries, joinYear } from './baseload'

const boundaries: Boundaries = {
  type: 'FeatureCollection',
  features: ['PJM', 'ERCO'].map((code) => ({
    type: 'Feature',
    properties: { code },
    geometry: { type: 'Point', coordinates: [0, 0] },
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
