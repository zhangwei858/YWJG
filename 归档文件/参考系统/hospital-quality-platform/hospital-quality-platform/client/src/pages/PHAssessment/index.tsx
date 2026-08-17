import { useEffect, useState } from 'react';
import { Card, Row, Col, Spin, Tag, Table, Progress, Space, Typography, Statistic, Divider, Tooltip } from 'antd';
import { TrophyOutlined, RiseOutlined, FallOutlined, MinusOutlined, CrownOutlined, AimOutlined } from '@ant-design/icons';
import ReactECharts from 'echarts-for-react';
import { apiPHAssessmentOverview } from '../../services/api';
import { useHospitalStore } from '../../stores/hospital';

const { Title, Text } = Typography;

interface DimensionStat {
  dimension: string;
  total: number;
  monitor_count: number;
  avg_score: number;
  avg_value: number;
  excellent: number;
  compliant: number;
  need_improve: number;
  noncompliant: number;
  avg_rank: number;
}

interface OverviewData {
  hospital: any;
  dimensions: DimensionStat[];
  overall: any;
  periodTrends: { period: string; score: number }[];
  rankInfo: any;
  grade: string;
  gradeDesc: string;
  avgScore: number;
}

const dimensionColors: Record<string, string> = {
  '医疗质量': '#5b6ef5',
  '运营效率': '#10b981',
  '持续发展': '#8b5cf6',
  '满意度评价': '#f59e0b',
  '国家监测': '#ec4899',
};

const gradeColors: Record<string, string> = {
  'A++': '#dc2626',
  'A+': '#ef4444',
  'A': '#f59e0b',
  'B+': '#eab308',
  'B': '#10b981',
  'C': '#5b6ef5',
};

export default function PHAssessmentOverview() {
  const { currentHospitalId } = useHospitalStore();
  const [data, setData] = useState<OverviewData | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    apiPHAssessmentOverview(currentHospitalId).then(d => {
      setData(d);
      setLoading(false);
    }).catch(() => setLoading(false));
  }, [currentHospitalId]);

  if (loading || !data) {
    return <div style={{ textAlign: 'center', padding: 100 }}><Spin size="large" /></div>;
  }

  const { overall, dimensions, periodTrends, rankInfo, grade, gradeDesc, avgScore } = data;

  const trendOption = {
    color: ['#5b6ef5'],
    tooltip: { trigger: 'axis' },
    grid: { left: 50, right: 30, top: 30, bottom: 40 },
    xAxis: { type: 'category', data: periodTrends.map(t => t.period), axisLabel: { fontSize: 11, color: '#64748b' }, axisLine: { lineStyle: { color: '#e2e8f0' } } },
    yAxis: { type: 'value', min: 70, max: 95, axisLabel: { fontSize: 11, color: '#64748b' }, splitLine: { lineStyle: { color: '#f1f5f9' } } },
    series: [{
      data: periodTrends.map(t => t.score),
      type: 'line',
      smooth: true,
      symbol: 'circle',
      symbolSize: 8,
      lineStyle: { width: 3, color: '#5b6ef5' },
      itemStyle: { color: '#5b6ef5', borderColor: '#fff', borderWidth: 2 },
      areaStyle: { color: { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: 'rgba(91,110,245,0.25)' }, { offset: 1, color: 'rgba(91,110,245,0.02)' }] } },
      label: { show: true, position: 'top', formatter: '{c}', fontSize: 12, fontWeight: 600, color: '#5b6ef5' },
    }],
  };

  const radarOption = {
    color: ['#5b6ef5'],
    tooltip: {},
    radar: {
      indicator: dimensions.map(d => ({ name: d.dimension, max: 100 })),
      shape: 'polygon',
      splitNumber: 5,
      axisName: { color: '#64748b', fontSize: 12 },
      splitArea: { areaStyle: { color: ['rgba(91,110,245,0.02)', 'rgba(91,110,245,0.04)', 'rgba(91,110,245,0.06)', 'rgba(91,110,245,0.08)', 'rgba(91,110,245,0.10)'] } },
      splitLine: { lineStyle: { color: '#e2e8f0' } },
      axisLine: { lineStyle: { color: '#e2e8f0' } },
    },
    series: [{
      type: 'radar',
      data: [{
        value: dimensions.map(d => Math.round(d.avg_score * 10) / 10),
        name: '本院',
        areaStyle: { color: 'rgba(91,110,245,0.15)' },
        lineStyle: { color: '#5b6ef5', width: 2 },
        itemStyle: { color: '#5b6ef5' },
      }],
    }],
  };

  const statusPieOption = {
    color: ['#10b981', '#5b6ef5', '#f59e0b', '#ef4444'],
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { bottom: 0, fontSize: 11, textStyle: { color: '#64748b' } },
    series: [{
      type: 'pie',
      radius: ['45%', '70%'],
      center: ['50%', '45%'],
      avoidLabelOverlap: true,
      itemStyle: { borderRadius: 8, borderColor: '#fff', borderWidth: 3 },
      label: { show: true, formatter: '{b}\n{d}%', fontSize: 11, color: '#64748b' },
      data: [
        { value: overall.excellent || 0, name: '优秀', itemStyle: { color: '#10b981' } },
        { value: overall.compliant || 0, name: '达标', itemStyle: { color: '#5b6ef5' } },
        { value: overall.need_improve || 0, name: '待改进', itemStyle: { color: '#f59e0b' } },
        { value: overall.noncompliant || 0, name: '不达标', itemStyle: { color: '#ef4444' } },
      ],
    }],
  };

  const dimColumns = [
    {
      title: '考核维度', dataIndex: 'dimension', key: 'dim', width: 120,
      render: (v: string) => <Space><span style={{ width: 4, height: 16, background: dimensionColors[v] || '#5b6ef5', borderRadius: 2, display: 'inline-block' }} /><Text strong>{v}</Text></Space>,
    },
    { title: '指标数', dataIndex: 'total', key: 'total', width: 70, align: 'center' as const },
    {
      title: '国家监测', dataIndex: 'monitor_count', key: 'monitor', width: 80, align: 'center' as const,
      render: (v: number) => v > 0 ? <Tag color="red">{v}项</Tag> : <Text type="secondary">-</Text>,
    },
    {
      title: '平均得分', dataIndex: 'avg_score', key: 'score', width: 100, align: 'center' as const,
      render: (v: number) => <Progress percent={Math.round(v)} size="small" format={() => v.toFixed(1)} strokeColor={v >= 85 ? '#10b981' : v >= 75 ? '#5b6ef5' : v >= 60 ? '#f59e0b' : '#ef4444'} />,
    },
    {
      title: '优秀', dataIndex: 'excellent', key: 'excellent', width: 60, align: 'center' as const,
      render: (v: number) => v > 0 ? <Tag color="green">{v}</Tag> : <Text type="secondary">0</Text>,
    },
    {
      title: '达标', dataIndex: 'compliant', key: 'compliant', width: 60, align: 'center' as const,
      render: (v: number) => v > 0 ? <Tag color="blue">{v}</Tag> : <Text type="secondary">0</Text>,
    },
    {
      title: '待改进', dataIndex: 'need_improve', key: 'improve', width: 70, align: 'center' as const,
      render: (v: number) => v > 0 ? <Tag color="orange">{v}</Tag> : <Text type="secondary">0</Text>,
    },
    {
      title: '不达标', dataIndex: 'noncompliant', key: 'noncompliant', width: 70, align: 'center' as const,
      render: (v: number) => v > 0 ? <Tag color="red">{v}</Tag> : <Text type="secondary">0</Text>,
    },
    {
      title: '全国平均排名', dataIndex: 'avg_rank', key: 'rank', width: 110, align: 'center' as const,
      render: (v: number) => v ? <Text style={{ color: v <= 500 ? '#10b981' : v <= 1000 ? '#5b6ef5' : '#f59e0b', fontWeight: 600 }}>第{Math.round(v)}名</Text> : <Text type="secondary">-</Text>,
    },
  ];

  return (
    <div>
      {/* 考核等级 Hero区 */}
      <Card style={{ marginBottom: 16, background: 'linear-gradient(135deg, #0f172a 0%, #1e1b4b 50%, #312e81 100%)', border: 'none', borderRadius: 16, overflow: 'hidden' }} bodyStyle={{ padding: '28px 32px' }}>
        <Row align="middle" gutter={32}>
          <Col flex="auto">
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 16 }}>
              <CrownOutlined style={{ fontSize: 28, color: '#fbbf24' }} />
              <Title level={4} style={{ color: '#fff', margin: 0 }}>三级公立医院绩效考核</Title>
              <Tag style={{ background: 'rgba(251, 191, 36, 0.12)', border: '1px solid rgba(251, 191, 36, 0.25)', color: '#fbbf24', fontSize: 12, borderRadius: 4 }}>2026年上半年考核周期</Tag>
            </div>
            <Text style={{ color: 'rgba(255,255,255,0.6)', fontSize: 13 }}>{gradeDesc}</Text>
            <Row gutter={48} style={{ marginTop: 20 }}>
              <Col>
                <div style={{ color: 'rgba(255,255,255,0.45)', fontSize: 12, marginBottom: 4 }}>考核指标总数</div>
                <div style={{ color: '#fff', fontSize: 24, fontWeight: 700 }}>{overall.total}<span style={{ fontSize: 13, color: 'rgba(199,210,254,0.35)', marginLeft: 6 }}>项</span></div>
              </Col>
              <Col>
                <div style={{ color: 'rgba(255,255,255,0.45)', fontSize: 12, marginBottom: 4 }}>国家监测指标</div>
                <div style={{ color: '#ffd666', fontSize: 24, fontWeight: 700 }}>{overall.monitor_total}<span style={{ fontSize: 13, color: 'rgba(199,210,254,0.35)', marginLeft: 6 }}>项</span></div>
              </Col>
              <Col>
                <div style={{ color: 'rgba(255,255,255,0.45)', fontSize: 12, marginBottom: 4 }}>全国平均排名</div>
                <div style={{ color: '#fff', fontSize: 24, fontWeight: 700 }}>第{Math.round(rankInfo?.avg_national_rank || 0)}<span style={{ fontSize: 13, color: 'rgba(199,210,254,0.35)', marginLeft: 4 }}>名</span></div>
              </Col>
              <Col>
                <div style={{ color: 'rgba(255,255,255,0.45)', fontSize: 12, marginBottom: 4 }}>省内排名</div>
                <div style={{ color: '#fff', fontSize: 24, fontWeight: 700 }}>第{Math.round(rankInfo?.avg_province_rank || 0)}<span style={{ fontSize: 13, color: 'rgba(199,210,254,0.35)', marginLeft: 4 }}>名</span></div>
              </Col>
            </Row>
          </Col>
          <Col>
            <div style={{ textAlign: 'center', position: 'relative' }}>
              <div style={{
                width: 160, height: 160, borderRadius: '50%',
                background: `conic-gradient(${gradeColors[grade] || '#5b6ef5'} ${avgScore * 3.6}deg, rgba(129,140,248,0.10) ${avgScore * 3.6}deg)`,
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                boxShadow: `0 0 40px ${gradeColors[grade] || '#5b6ef5'}33`,
              }}>
                <div style={{
                  width: 128, height: 128, borderRadius: '50%',
                  background: 'linear-gradient(135deg, #1e1b4b, #312e81)',
                  display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
                }}>
                  <div style={{ fontSize: 36, fontWeight: 800, color: gradeColors[grade] || '#5b6ef5', lineHeight: 1 }}>{grade}</div>
                  <div style={{ fontSize: 11, color: 'rgba(199,210,254,0.35)', marginTop: 4 }}>考核等级</div>
                  <Divider style={{ background: 'rgba(255,255,255,0.1)', margin: '6px 0', width: 60 }} />
                  <div style={{ fontSize: 18, fontWeight: 700, color: '#fff' }}>{avgScore}<span style={{ fontSize: 11, color: 'rgba(199,210,254,0.35)' }}>分</span></div>
                </div>
              </div>
            </div>
          </Col>
        </Row>
      </Card>

      {/* 核心统计卡片 */}
      <Row gutter={16} style={{ marginBottom: 16 }}>
        {[
          { label: '优秀指标', value: overall.excellent || 0, total: overall.total, color: '#10b981', icon: <TrophyOutlined /> },
          { label: '达标指标', value: overall.compliant || 0, total: overall.total, color: '#5b6ef5', icon: <AimOutlined /> },
          { label: '待改进指标', value: overall.need_improve || 0, total: overall.total, color: '#f59e0b', icon: <MinusOutlined /> },
          { label: '不达标指标', value: overall.noncompliant || 0, total: overall.total, color: '#ef4444', icon: <FallOutlined /> },
          { label: '上升趋势', value: overall.rising || 0, total: overall.total, color: '#10b981', icon: <RiseOutlined /> },
          { label: '下降趋势', value: overall.declining || 0, total: overall.total, color: '#ef4444', icon: <FallOutlined /> },
        ].map((item, idx) => (
          <Col span={4} key={idx}>
            <Card size="small" className="hover-card" bodyStyle={{ padding: '16px 12px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 8 }}>
                <div style={{ width: 32, height: 32, borderRadius: 8, background: `${item.color}15`, display: 'flex', alignItems: 'center', justifyContent: 'center', color: item.color, fontSize: 16 }}>
                  {item.icon}
                </div>
                <Text style={{ fontSize: 12, color: '#64748b' }}>{item.label}</Text>
              </div>
              <div style={{ display: 'flex', alignItems: 'baseline', gap: 4 }}>
                <Text style={{ fontSize: 24, fontWeight: 700, color: item.color }}>{item.value}</Text>
                <Text style={{ fontSize: 12, color: '#cbd5e1' }}>/ {item.total}</Text>
              </div>
              <Progress percent={Math.round((item.value / item.total) * 100)} size="small" strokeColor={item.color} trailColor="#f1f5f9" format={() => ''} />
            </Card>
          </Col>
        ))}
      </Row>

      {/* 图表区 */}
      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={10}>
          <Card title="考核得分趋势" size="small" className="hover-card">
            <ReactECharts option={trendOption} style={{ height: 240 }} />
          </Card>
        </Col>
        <Col span={7}>
          <Card title="维度得分雷达" size="small" className="hover-card">
            <ReactECharts option={radarOption} style={{ height: 240 }} />
          </Card>
        </Col>
        <Col span={7}>
          <Card title="指标达标分布" size="small" className="hover-card">
            <ReactECharts option={statusPieOption} style={{ height: 240 }} />
          </Card>
        </Col>
      </Row>

      {/* 排名信息 */}
      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={6}>
          <Card size="small" className="hover-card" bodyStyle={{ padding: 16 }}>
            <Statistic title="全国排名前500指标数" value={rankInfo?.top500_count || 0} suffix="项" valueStyle={{ color: '#10b981' }} />
          </Card>
        </Col>
        <Col span={6}>
          <Card size="small" className="hover-card" bodyStyle={{ padding: 16 }}>
            <Statistic title="省内排名前20指标数" value={rankInfo?.top20_province || 0} suffix="项" valueStyle={{ color: '#5b6ef5' }} />
          </Card>
        </Col>
        <Col span={6}>
          <Card size="small" className="hover-card" bodyStyle={{ padding: 16 }}>
            <Statistic title="全国平均排名" value={Math.round(rankInfo?.avg_national_rank || 0)} prefix="第" suffix="名" valueStyle={{ color: '#8b5cf6' }} />
          </Card>
        </Col>
        <Col span={6}>
          <Card size="small" className="hover-card" bodyStyle={{ padding: 16 }}>
            <Statistic title="省内平均排名" value={Math.round(rankInfo?.avg_province_rank || 0)} prefix="第" suffix="名" valueStyle={{ color: '#f59e0b' }} />
          </Card>
        </Col>
      </Row>

      {/* 维度统计表 */}
      <Card title="各维度考核情况" size="small" className="hover-card">
        <Table
          columns={dimColumns}
          dataSource={dimensions}
          rowKey="dimension"
          pagination={false}
          size="small"
        />
      </Card>
    </div>
  );
}
