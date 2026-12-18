import { Table, Text } from '@mantine/core'

import { type Baseload, topGrowing } from './baseload'

const COUNT = 10

const mwFormat = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 })

interface TopGrowingProps {
  rows: Baseload[]
  year: number
}

export function TopGrowing({ rows, year }: TopGrowingProps) {
  const top = topGrowing(rows, year, COUNT)
  return (
    <div>
      <Text fw={600} size="sm" mb="xs">
        Fastest-growing BAs, {year}
      </Text>
      <Table striped>
        <Table.Thead>
          <Table.Tr>
            <Table.Th>#</Table.Th>
            <Table.Th>BA</Table.Th>
            <Table.Th ta="right">Index</Table.Th>
            <Table.Th ta="right">MW</Table.Th>
          </Table.Tr>
        </Table.Thead>
        <Table.Tbody>
          {top.map((row, i) => (
            <Table.Tr key={row.code}>
              <Table.Td>{i + 1}</Table.Td>
              <Table.Td>{row.name}</Table.Td>
              <Table.Td ta="right">{Math.round(row.index)}</Table.Td>
              <Table.Td ta="right">{mwFormat.format(row.baseload_mw)}</Table.Td>
            </Table.Tr>
          ))}
        </Table.Tbody>
      </Table>
    </div>
  )
}
