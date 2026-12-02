import { useState } from 'react'

import type { AnalysisDetails, AnalysisSubmission } from '@/api/analysis'

/**
 * 이력에서 연 분석은 그때 쓴 설정(분석 방식·숨김 시트 포함)을 화면에도 보여준다.
 *
 * 숨김 시트를 포함해 분석한 결과를 열었는데 스위치가 꺼져 보이면, 그 상태로
 * 다시 분석할 때 설정이 달라진다. 새로 연 분석마다 한 번만 맞춘다.
 */
export const useOpenedSettings = (
  opened: AnalysisSubmission | AnalysisDetails | undefined,
  apply: (details: AnalysisDetails) => void,
) => {
  const [syncedId, setSyncedId] = useState<string | null>(null)
  if (!opened && syncedId) setSyncedId(null) // 닫았다가 같은 분석을 다시 열어도 다시 맞춘다
  if (opened && 'includeHiddenSheets' in opened && opened.analysisId !== syncedId) {
    setSyncedId(opened.analysisId)
    apply(opened)
  }
}
