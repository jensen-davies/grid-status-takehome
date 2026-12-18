import { Table, Text } from '@mantine/core'

import type { IndexedBaseload } from './baseload'

const mwFormat = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 })

interface TopGrowingProps {
  /** The year's top BAs, already ranked. */
  top: IndexedBaseload[]
  year: number
  /** Called with a BA's code when the mouse enters its row, and null when it leaves. */
  onHover: (code: string | null) => void
}

export function TopGrowing({ top, year, onHover }: TopGrowingProps) {
  return (
    <div>
      <Text fw={600} size="sm" mb="xs">
        Fastest-growing BAs, {year}
      </Text>
      {top.length === 0 ? (
        <Text size="sm" c="dimmed">
          No BA grew since its base year.
        </Text>
      ) : (
        // Fixed layout keeps column widths set, so long names cut off instead of wrapping.
        <Table striped highlightOnHover layout="fixed">
          <Table.Thead>
            <Table.Tr>
              <Table.Th w={36}>#</Table.Th>
              <Table.Th>BA</Table.Th>
              <Table.Th w={64} ta="right">
                Index
              </Table.Th>
              <Table.Th w={80} ta="right">
                MW
              </Table.Th>
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {top.map((row, i) => (
              <Table.Tr
                key={row.code}
                onMouseEnter={() => onHover(row.code)}
                onMouseLeave={() => onHover(null)}
              >
                <Table.Td>{i + 1}</Table.Td>
                <Table.Td>
                  {/* title shows the full name in a native tooltip on hover. */}
                  <Text inherit truncate title={row.name}>
                    {row.name}
                  </Text>
                </Table.Td>
                <Table.Td ta="right">{Math.round(row.index)}</Table.Td>
                <Table.Td ta="right">{mwFormat.format(row.baseload_mw)}</Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      )}
    </div>
  )
}
