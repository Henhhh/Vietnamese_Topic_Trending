import { useEffect, useState } from 'react'
import { getKeywords } from '../api'
import { RANGES, formatGrowth, formatNumber } from '../labels'
import Sparkline from './Sparkline'

// Keywords by growth over the selected range, next to the topic list: a topic lasts at most 48 hours, so
// a keyword is what can show a 7-day trend. Follows the range and source filters of the page.
export default function KeywordTrends({ range, source }) {
  const [state, setState] = useState({ status: 'loading', keywords: [] })

  useEffect(() => {
    let stale = false
    setState((s) => ({ ...s, status: 'loading' }))
    getKeywords({ range, source, sort: 'growth', limit: 8 })
      .then((data) => !stale && setState({ status: 'ready', keywords: data.keywords }))
      .catch(() => !stale && setState({ status: 'error', keywords: [] }))
    return () => {
      stale = true
    }
  }, [range, source])

  const { status, keywords } = state
  return (
    <section className="panel keyword-panel">
      <div className="table-heading">
        <div>
          <h2>Từ khóa nổi bật</h2>
          <p>
            Số bài chứa từ khóa trong <strong>{RANGES[range]} gần nhất</strong>, so với kỳ trước
          </p>
        </div>
      </div>
      {status === 'loading' && keywords.length === 0 && <p className="state">Đang tải từ khóa…</p>}
      {status === 'error' && <p className="state">Không tải được từ khóa.</p>}
      {status === 'ready' && keywords.length === 0 && <p className="state">Chưa có từ khóa nào đủ số bài.</p>}
      {keywords.length > 0 && (
        <div className="desktop-table-wrap">
          <table className="keyword-table">
            <thead>
              <tr>
                <th>Từ khóa</th>
                <th>Số bài viết</th>
                <th>Số nguồn</th>
                <th>Mức tăng</th>
                <th>Diễn biến</th>
              </tr>
            </thead>
            <tbody>
              {keywords.map((k) => (
                <tr key={k.keyword}>
                  <td>
                    <strong>{k.keyword}</strong>
                  </td>
                  <td>{formatNumber(k.article_count)}</td>
                  <td>{k.source_count}</td>
                  <td>
                    {k.growth_pct == null ? (
                      <span className="growth-unknown">{formatGrowth(null)}</span>
                    ) : (
                      <span className={k.growth_pct < 0 ? 'growth negative' : 'growth'}>{formatGrowth(k.growth_pct)}</span>
                    )}
                  </td>
                  <td className="cell-spark">
                    <Sparkline counts={k.sparkline} down={(k.growth_pct ?? 1) < 0} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
