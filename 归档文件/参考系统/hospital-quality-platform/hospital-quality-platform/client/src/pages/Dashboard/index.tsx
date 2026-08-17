import { useEffect, useState } from 'react';
import { Row, Col, Card, Statistic, Progress, Tag, List, Badge, Empty, Spin, Space, Typography } from 'antd';
import {
  CheckCircleOutlined, WarningOutlined, FileProtectOutlined,
  MedicineBoxOutlined, ExperimentOutlined, AlertOutlined,
  ArrowUpOutlined, ArrowDownOutlined,
} from '@ant-design/icons';
import { useHospitalStore } from '../../stores/hospital';
import { apiDashboardOverview, apiIndicatorTrends, apiAlerts } from '../../services/api';
import ChartCard from '../../components/ChartCard';

const { Text } = Typography;

const levelColors: Record<string, string> = {
  '红色': '#ef4444', '橙色': '#f59e0b', '黄色': '#eab308',
};

const chartColors = ['#5b6ef5', '#06b6d4', '#10b981', '#f59e0b', '#ef4444', '#8b5cf6', '#14b8a6', '#ec4899'];

export default function Dashboard() {
  const { currentHospitalId } = useHospitalStore();
  const [overview, setOverview] = useState<any>(null);
  const [trends, setTrends] = useState<any[]>([]);
  const [alerts, setAlerts] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([
      apiDashboardOverview(currentHospitalId),
      apiIndicatorTrends(currentHospitalId),
      apiAlerts(currentHospitalId),
    ]).then(([ov, tr, al]) => {
      setOverview(ov);
      setTrends(tr);
      setAlerts(al.slice(0, 8));
    }).finally(() => setLoading(false));
  }, [currentHospitalId]);

  if (loading || !overview) {
    return <div style={{ textAlign: 'center', padding: 100 }}><Spin size="large" /></div>;
  }

  const coreTotal = (overview.coreSystems || []).reduce((s: number, r: any) => s + r.count, 0);
  const coreCompliant = (overview.coreSystems || []).filter((r: any) => r.status === '执行中').reduce((s: number, r: any) => s + r.count, 0);
  const coreRate = coreTotal > 0 ? Math.round((coreCompliant / coreTotal) * 100) : 0;

  const recordTotal = (overview.records || []).reduce((s: number, r: any) => s + r.count, 0);
  const gradeA = (overview.records || []).find((r: any) => r.status === '甲级');
  const gradeARate = recordTotal > 0 && gradeA ? Math.round((gradeA.count / recordTotal) * 100) : 0;

  const surgChecked = overview.surgeries?.checked || 0;
  const surgTotal = overview.surgeries?.total || 0;
  const surgRate = surgTotal > 0 ? Math.round((surgChecked / surgTotal) * 100) : 0;

  const indCompliant = overview.indicators?.compliant || 0;
  const indTotal = overview.indicators?.total || 0;
  const indRate = indTotal > 0 ? Math.round((indCompliant / indTotal) * 100) : 0;

  const alertCount = (overview.alerts || []).reduce((s: number, r: any) => s + r.count, 0);
  const drugUnreasonable = overview.drugs?.unreasonable || 0;
  const drugAudited = overview.drugs?.audited || 0;
  const drugRate = drugAudited > 0 ? Math.round((drugUnreasonable / drugAudited) * 100) : 0;

  const trendIndicators = trends.slice(0, 6);
  const trendOption = {
    color: chartColors,
    tooltip: { trigger: 'axis' },
    legend: { data: trendIndicators.map((t: any) => t.name), bottom: 0, type: 'scroll', textStyle: { fontSize: 11 } },
    grid: { left: '3%', right: '4%', bottom: '15%', top: '5%', containLabel: true },
    xAxis: { type: 'category', data: ['1月','2月','3月','4月','5月','6月','7月'], axisLine: { lineStyle: { color: '#e2e8f0' } }, axisLabel: { color: '#64748b' } },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLabel: { color: '#64748b' } },
    series: trendIndicators.map((t: any) => ({
      name: t.name,
      type: 'line',
      smooth: true,
      data: t.data.map((d: any) => d.value),
      lineStyle: { width: 2.5 },
      symbolSize: 6,
    })),
  };

  const corePieOption = {
    color: ['#10b981', '#f59e0b', '#ef4444'],
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { bottom: 0, left: 'center', textStyle: { fontSize: 11, color: '#64748b' } },
    series: [{
      type: 'pie', radius: ['42%', '68%'], center: ['50%', '42%'],
      avoidLabelOverlap: false,
      itemStyle: { borderRadius: 8, borderColor: '#fff', borderWidth: 3 },
      label: { show: false },
      emphasis: { label: { show: true, fontSize: 14, fontWeight: 'bold' }, itemStyle: { shadowBlur: 10, shadowColor: 'rgba(0,0,0,0.1)' } },
      data: (overview.coreSystems || []).map((r: any) => ({
        name: r.status, value: r.count,
        itemStyle: { color: r.status === '执行中' ? '#10b981' : r.status === '待落实' ? '#f59e0b' : '#ef4444' },
      })),
    }],
  };

  const recordBarOption = {
    color: ['#10b981', '#f59e0b', '#ef4444'],
    tooltip: { trigger: 'axis' },
    grid: { left: '3%', right: '4%', bottom: '3%', top: '8%', containLabel: true },
    xAxis: { type: 'category', data: (overview.records || []).map((r: any) => r.status), axisLine: { lineStyle: { color: '#e2e8f0' } }, axisLabel: { color: '#64748b' } },
    yAxis: { type: 'value', splitLine: { lineStyle: { color: '#f1f5f9' } }, axisLabel: { color: '#64748b' } },
    series: [{
      type: 'bar', barWidth: '40%',
      data: (overview.records || []).map((r: any) => ({
        value: r.count,
        itemStyle: {
          color: r.status === '甲级' ? { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: '#34d399' }, { offset: 1, color: '#10b981' }] } :
                r.status === '乙级' ? { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: '#fbbf24' }, { offset: 1, color: '#f59e0b' }] } :
                { type: 'linear', x: 0, y: 0, x2: 0, y2: 1, colorStops: [{ offset: 0, color: '#f87171' }, { offset: 1, color: '#ef4444' }] },
          borderRadius: [6, 6, 0, 0],
        },
      })),
      label: { show: true, position: 'top', color: '#64748b', fontSize: 11 },
    }],
  };

  const surgData = overview.surgeries;
  const surgOption = {
    color: ['#10b981', '#ef4444'],
    tooltip: { trigger: 'item' },
    legend: { bottom: 0, left: 'center', textStyle: { fontSize: 11, color: '#64748b' } },
    series: [{
      type: 'pie', radius: ['40%', '65%'], center: ['50%', '45%'],
      itemStyle: { borderRadius: 6, borderColor: '#fff', borderWidth: 2 },
      data: [
        { name: '安全核查完成', value: surgChecked, itemStyle: { color: '#10b981' } },
        { name: '安全核查未完成', value: surgTotal - surgChecked, itemStyle: { color: '#ef4444' } },
      ],
      label: { formatter: '{b}\n{d}%', color: '#64748b', fontSize: 11 },
    }],
  };

  return (
    <div className="page-container">
      <Row gutter={[16, 16]}>
        <Col xs={24} sm={12} lg={4}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #eef2ff, #e0e7ff)' }}>
            <Statistic
              title={<span style={{ fontSize: 13, color: '#64748b' }}>核心制度执行率</span>}
              value={coreRate}
              suffix="%"
              prefix={<AuditIcon />}
              valueStyle={{ color: '#5b6ef5', fontSize: 28, fontWeight: 700 }}
            />
            <div style={{ marginTop: 8 }}>
              <Progress percent={coreRate} size="small" strokeColor={{ '0%': '#818cf8', '100%': '#5b6ef5' }} trailColor="#e0e7ff" />
            </div>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={4}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #ecfdf5, #d1fae5)' }}>
            <Statistic
              title={<span style={{ fontSize: 13, color: '#64748b' }}>病历甲级率</span>}
              value={gradeARate}
              suffix="%"
              prefix={<FileProtectOutlined />}
              valueStyle={{ color: '#10b981', fontSize: 28, fontWeight: 700 }}
            />
            <div style={{ marginTop: 8 }}>
              <Progress percent={gradeARate} size="small" strokeColor={{ '0%': '#34d399', '100%': '#10b981' }} trailColor="#d1fae5" />
            </div>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={4}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #fffbeb, #fef3c7)' }}>
            <Statistic
              title={<span style={{ fontSize: 13, color: '#64748b' }}>手术安全核查率</span>}
              value={surgRate}
              suffix="%"
              prefix={<MedicineBoxOutlined />}
              valueStyle={{ color: '#f59e0b', fontSize: 28, fontWeight: 700 }}
            />
            <div style={{ marginTop: 8 }}>
              <Progress percent={surgRate} size="small" strokeColor={{ '0%': '#fbbf24', '100%': '#f59e0b' }} trailColor="#fef3c7" />
            </div>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={4}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #f5f3ff, #ede9fe)' }}>
            <Statistic
              title={<span style={{ fontSize: 13, color: '#64748b' }}>指标达标率</span>}
              value={indRate}
              suffix="%"
              prefix={<CheckCircleOutlined />}
              valueStyle={{ color: '#8b5cf6', fontSize: 28, fontWeight: 700 }}
            />
            <div style={{ marginTop: 8, fontSize: 12, color: '#94a3b8' }}>
              达标 {indCompliant}/{indTotal} 项
            </div>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={4}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #fef2f2, #fee2e2)' }}>
            <Statistic
              title={<span style={{ fontSize: 13, color: '#64748b' }}>待处理预警</span>}
              value={alertCount}
              prefix={<AlertOutlined />}
              valueStyle={{ color: '#ef4444', fontSize: 28, fontWeight: 700 }}
            />
            <div style={{ marginTop: 8 }}>
              <Space size={4}>
                {(overview.alerts || []).map((a: any) => (
                  <Tag key={a.level} color={levelColors[a.level]} style={{ fontSize: 11, borderRadius: 4 }}>
                    {a.level} {a.count}
                  </Tag>
                ))}
              </Space>
            </div>
          </Card>
        </Col>
        <Col xs={24} sm={12} lg={4}>
          <Card className="stat-card" bordered={false} style={{ background: 'linear-gradient(135deg, #ecfeff, #cffafe)' }}>
            <Statistic
              title={<span style={{ fontSize: 13, color: '#64748b' }}>不合理用药率</span>}
              value={drugRate}
              suffix="%"
              prefix={<ExperimentOutlined />}
              valueStyle={{ color: '#06b6d4', fontSize: 28, fontWeight: 700 }}
            />
            <div style={{ marginTop: 8, fontSize: 12, color: '#94a3b8' }}>
              审核 {drugAudited} 例 · 不合理 {drugUnreasonable} 例
            </div>
          </Card>
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={16}>
          <ChartCard title="质量指标趋势分析" option={trendOption} height={340} loading={loading} />
        </Col>
        <Col xs={24} lg={8}>
          <ChartCard title="核心制度执行情况" option={corePieOption} height={340} loading={loading} />
        </Col>
      </Row>

      <Row gutter={[16, 16]} style={{ marginTop: 16 }}>
        <Col xs={24} lg={8}>
          <ChartCard title="病历质量等级分布" option={recordBarOption} height={280} loading={loading} />
        </Col>
        <Col xs={24} lg={8}>
          <ChartCard title="手术安全核查执行情况" option={surgOption} height={280} loading={loading} />
        </Col>
        <Col xs={24} lg={8}>
          <Card title="最新预警" className="chart-card" styles={{ body: { padding: '8px 16px' } }}>
            {alerts.length === 0 ? (
              <Empty description="暂无预警" style={{ padding: 40 }} />
            ) : (
              <List
                dataSource={alerts}
                renderItem={(item: any) => (
                  <List.Item style={{ padding: '10px 0', borderBottom: '1px solid #f1f5f9' }}>
                    <div style={{ width: '100%' }}>
                      <Space size={6} style={{ marginBottom: 2 }}>
                        <Badge color={levelColors[item.level]} />
                        <Text strong style={{ fontSize: 13, color: '#1e293b' }}>{item.title}</Text>
                      </Space>
                      <div style={{ fontSize: 12, color: '#94a3b8', paddingLeft: 18 }}>
                        {item.dept_name} · {item.created_at?.substring(5, 16)}
                      </div>
                    </div>
                  </List.Item>
                )}
              />
            )}
          </Card>
        </Col>
      </Row>
    </div>
  );
}

function AuditIcon() {
  return <CheckCircleOutlined style={{ fontSize: 20 }} />;
}
