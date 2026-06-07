export function QualityBar({ score }: { score: number }) {
  const filled = Math.round(score / 10)
  const bar = '█'.repeat(filled) + '░'.repeat(Math.max(0, 10 - filled))
  const color = score >= 80 ? 'text-green-400' : score >= 60 ? 'text-yellow-400' : 'text-red-400'

  return (
    <span className={`font-mono ${color}`}>
      {bar} {score.toFixed(0)}
    </span>
  )
}
