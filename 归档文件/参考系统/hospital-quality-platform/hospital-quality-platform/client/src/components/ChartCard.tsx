import ReactECharts from 'echarts-for-react';
import { Card, Spin } from 'antd';

interface Props {
  title: string;
  option: any;
  height?: number;
  loading?: boolean;
  extra?: React.ReactNode;
}

export default function ChartCard({ title, option, height = 320, loading, extra }: Props) {
  return (
    <Card className="chart-card" title={title} extra={extra} styles={{ body: { padding: '12px 16px' } }}>
      {loading ? (
        <div style={{ height, display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
          <Spin />
        </div>
      ) : (
        <ReactECharts option={option} style={{ height }} />
      )}
    </Card>
  );
}
