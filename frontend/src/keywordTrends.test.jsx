// @vitest-environment jsdom
// The keyword block of the Overview page: rows, "Chưa đủ dữ liệu" for an unknown growth, and its own error text.
import { cleanup, render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import * as api from './api'
import KeywordTrends from './components/KeywordTrends'

vi.mock('./api', async (importOriginal) => ({ ...(await importOriginal()), getKeywords: vi.fn() }))
vi.mock('./components/Sparkline', () => ({ default: () => null }))

afterEach(cleanup)

const keyword = (over) => ({
  keyword: 'vàng', article_count: 6, previous_count: 3, source_count: 3, growth_pct: 100, sparkline: [1, 2, 3], ...over,
})

describe('KeywordTrends', () => {
  it('asks for the range and source it is given and lists the keywords', async () => {
    api.getKeywords.mockResolvedValue({
      keywords: [keyword(), keyword({ keyword: 'mưa', growth_pct: null }), keyword({ keyword: 'đều', growth_pct: -20 })],
    })
    render(<KeywordTrends range="7d" source="dantri" />)
    await screen.findByText('vàng')
    expect(api.getKeywords).toHaveBeenCalledWith(expect.objectContaining({ range: '7d', source: 'dantri' }))
    expect(screen.getByText('↑ 100%')).toBeTruthy()
    expect(screen.getByText('↓ 20%')).toBeTruthy()
    expect(screen.getByText('Chưa đủ dữ liệu')).toBeTruthy()
  })

  it('says so when no keyword has enough articles', async () => {
    api.getKeywords.mockResolvedValue({ keywords: [] })
    render(<KeywordTrends range="24h" source="" />)
    await screen.findByText('Chưa có từ khóa nào đủ số bài.')
  })

  it('shows its own error text without a retry button', async () => {
    api.getKeywords.mockRejectedValue(new Error('network'))
    render(<KeywordTrends range="24h" source="" />)
    await waitFor(() => expect(screen.getByText('Không tải được từ khóa.')).toBeTruthy())
    expect(screen.queryByRole('button')).toBeNull()
  })
})
