import ReactECharts from 'echarts-for-react'

interface DataItem {
  provider: string
  total: number
  calls: number
}

interface DateItem {
  date: string
  total: number
}

export function ProviderCostChart({ data }: { data: DataItem[] }) {
  const option = {
    tooltip: { trigger: 'item', formatter: '{b}: ￥{c}' },
    series: [{
      type: 'pie',
      radius: ['30%', '70%'],
      data: data.map(d => ({ name: d.provider, value: d.total })),
      label: { color: '#94a3b8', formatter: '{b}\n￥{d}' },
      itemStyle: { borderRadius: 6 },
    }],
  }
  return <ReactECharts option={option} style={{ height: 300 }} />
}

export function TrendChart({ data }: { data: DateItem[] }) {
  const option = {
    tooltip: { trigger: 'axis' },
    xAxis: {
      type: 'category',
      data: data.map(d => d.date),
      axisLabel: { color: '#94a3b8' },
    },
    yAxis: {
      type: 'value',
      axisLabel: { color: '#94a3b8', formatter: '￥{value}' },
    },
    series: [{
      type: 'line',
      data: data.map(d => d.total),
      smooth: true,
      areaStyle: { color: 'rgba(59,130,246,0.2)' },
      lineStyle: { color: '#3b82f6', width: 2 },
      itemStyle: { color: '#3b82f6' },
    }],
    grid: { left: 60, right: 20, top: 20, bottom: 30 },
  }
  return <ReactECharts option={option} style={{ height: 250 }} />
}
