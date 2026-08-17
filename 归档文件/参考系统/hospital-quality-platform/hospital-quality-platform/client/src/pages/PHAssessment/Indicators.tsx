import { useEffect, useState } from 'react';
import { Card, Row, Col, Spin, Tag, Table, Progress, Space, Typography, Select, Input, Tooltip, Statistic, Badge, Modal, Descriptions, Divider } from 'antd';
import { TrophyOutlined, SearchOutlined, RiseOutlined, FallOutlined, MinusOutlined, CrownOutlined, AimOutlined, DatabaseOutlined } from '@ant-design/icons';
import ReactECharts from 'echarts-for-react';
import { apiPHAssessmentIndicators, apiPHAssessmentIndicator } from '../../services/api';
import { useHospitalStore } from '../../stores/hospital';

const { Title, Text } = Typography;

interface Indicator {
  id: number;
  dimension: string;
  indicator_code: string;
  indicator_name: string;
  unit: string;
  target_value: string;
  direction: string;
  is_national_monitor: boolean;
  weight: number;
  current_value: number;
  score: number;
  max_score: number;
  national_avg: number;
  province_avg: number;
  rank_national: number;
  rank_province: number;
  trend: string;
  status: string;
  eval_period: string;
  data_source: string;
  remark: string;
}

interface DimGroup {
  dimension: string;
  count: number;
  monitorCount: number;
  avgScore: number;
  indicators: Indicator[];
}

const dimensionColors: Record<string, string> = {
  '医疗质量': '#5b6ef5',
  '运营效率': '#10b981',
  '持续发展': '#8b5cf6',
  '满意度评价': '#f59e0b',
  '国家监测': '#ec4899',
};

const statusColors: Record<string, string> = {
  '优秀': 'green',
  '达标': 'blue',
  '待改进': 'orange',
  '不达标': 'red',
};

const trendIcons: Record<string, any> = {
  '上升': <RiseOutlined style={{ color: '#10b981' }} />,
  '下降': <FallOutlined style={{ color: '#ef4444' }} />,
  '持平': <MinusOutlined style={{ color: '#94a3b8' }} />,
};

export default function PHAssessmentIndicators() {
  const { currentHospitalId } = useHospitalStore();
  const [data, setData] = useState<{ dimensions: DimGroup[]; total: number } | null>(null);
  const [loading, setLoading] = useState(true);
  const [dimension, setDimension] = useState('全部');
  const [search, setSearch] = useState('');
  const [detailModal, setDetailModal] = useState<Indicator | null>(null);
  const [detailData, setDetailData] = useState<any>(null);
  const [detailLoading, setDetailLoading] = useState(false);

  useEffect(() => {
    setLoading(true);
    apiPHAssessmentIndicators(currentHospitalId, dimension).then(d => {
      setData(d);
      setLoading(false);
    }).catch(() => setLoading(false));
  }, [currentHospitalId, dimension]);

  const showDetail = (record: Indicator) => {
    setDetailModal(record);
    setDetailLoading(true);
    apiPHAssessmentIndicator(record.id, currentHospitalId).then(d => {
      setDetailData(d);
      setDetailLoading(false);
    }).catch(() => setDetailLoading(false));
  };

  if (loading || !data) {
    return <div style={{ textAlign: 'center', padding: 100 }}><Spin size="large" /></div>;
  }

  const allIndicators = data.dimensions.flatMap(d => d.indicators);
  const filtered = search
    ? allIndicators.filter(i => i.indicator_name.includes(search) || i.indicator_code.includes(search))
    : allIndicators;

  // 统计摘要
  const excellent = allIndicators.filter(i => i.status === '优秀').length;
  const compliant = allIndicators.filter(i => i.status === '达标').length;
  const needImprove = allIndicators.filter(i => i.status === '待改进').length;
  const noncompliant = allIndicators.filter(i => i.status === '不达标').length;
  const monitorCount = allIndicators.filter(i => i.is_national_monitor).length;

  const columns = [
    {
      title: '指标编码', dataIndex: 'indicator_code', key: 'code', width: 80,
      render: (v: string, r: Indicator) => (
        <Space size={4}>
          {r.is_national_monitor && <Tooltip title="国家监测指标"><CrownOutlined style={{ color: '#ef4444', fontSize: 12 }} /></Tooltip>}
          <Text code style={{ fontSize: 11 }}>{v}</Text>
        </Space>
      ),
    },
    {
      title: '指标名称', dataIndex: 'indicator_name', key: 'name', width: 260,
      render: (v: string) => <Text strong style={{ fontSize: 13 }}>{v}</Text>,
    },
    {
      title: '维度', dataIndex: 'dimension', key: 'dim', width: 100,
      render: (v: string) => <Tag color={dimensionColors[v] || 'blue'} style={{ fontSize: 11 }}>{v}</Tag>,
    },
    {
      title: '目标值', dataIndex: 'target_value', key: 'target', width: 80,
      render: (v: string) => <Text style={{ fontSize: 12, color: '#64748b' }}>{v}</Text>,
    },
    {
      title: '当前值', dataIndex: 'current_value', key: 'current', width: 90, align: 'center' as const,
      render: (v: number, r: Indicator) => (
        <Tooltip title={`单位: ${r.unit || '-'}`}>
          <Text style={{ fontSize: 13, fontWeight: 600, color: '#1e293b' }}>{v}{r.unit && <Text style={{ fontSize: 11, color: '#94a3b8' }}> {r.unit}</Text>}</Text>
        </Tooltip>
      ),
    },
    {
      title: '全国均值', dataIndex: 'national_avg', key: 'natl', width: 80, align: 'center' as const,
      render: (v: number, r: Indicator) => (
        <Text style={{ fontSize: 12, color: v <= r.current_value ? '#10b981' : '#94a3b8' }}>{v}</Text>
      ),
    },
    {
      title: '得分', dataIndex: 'score', key: 'score', width: 110, align: 'center' as const,
      render: (v: number) => <Progress percent={Math.round(v)} size="small" format={() => v.toFixed(1)} strokeColor={v >= 85 ? '#10b981' : v >= 75 ? '#5b6ef5' : v >= 60 ? '#f59e0b' : '#ef4444'} />,
    },
    {
      title: '全国排名', dataIndex: 'rank_national', key: 'rankN', width: 90, align: 'center' as const,
      render: (v: number) => v ? <Text style={{ fontWeight: 600, color: v <= 500 ? '#10b981' : v <= 1000 ? '#5b6ef5' : '#f59e0b' }}>第{v}名</Text> : <Text type="secondary">-</Text>,
    },
    {
      title: '趋势', dataIndex: 'trend', key: 'trend', width: 60, align: 'center' as const,
      render: (v: string) => trendIcons[v] || <MinusOutlined />,
    },
    {
      title: '状态', dataIndex: 'status', key: 'status', width: 80, align: 'center' as const,
      render: (v: string) => <Tag color={statusColors[v] || 'default'}>{v}</Tag>,
    },
    {
      title: '操作', key: 'action', width: 70, align: 'center' as const,
      render: (_: any, r: Indicator) => <a onClick={() => showDetail(r)} style={{ fontSize: 12 }}>详情</a>,
    },
  ];

  // 维度分布柱状图
  const dimBarOption = {
    tooltip: { trigger: 'axis' },
    grid: { left: 60, right: 20, top: 20, bottom: 30 },
    xAxis: { type: 'category', data: data.dimensions.map(d => d.dimension), axisLabel: { fontSize: 11 } },
    yAxis: { type: 'value', max: 100, axisLabel: { fontSize: 11 } },
    series: [{
      data: data.dimensions.map(d => Math.round(d.avgScore * 10) / 10),
      type: 'bar',
      barWidth: 32,
      itemStyle: {
        borderRadius: [6, 6, 0, 0],
        color: (params: any) => dimensionColors[params.name] || '#5b6ef5',
      },
      label: { show: true, position: 'top', formatter: '{c}', fontSize: 12, fontWeight: 600 },
    }],
  };

  return (
    <div>
      {/* 统计摘要 */}
      <Row gutter={16} style={{ marginBottom: 16 }}>
        <Col span={4}>
          <Card size="small" className="hover-card" bodyStyle={{ padding: 14 }}>
            <Statistic title="考核指标总数" value={data.total} suffix="项" valueStyle={{ color: '#5b6ef5' }} />
          </Card>
        </Col>
        <Col span={4}>
          <Card size="small" className="hover-card" bodyStyle={{ padding: 14 }}>
            <Statistic title="国家监测指标" value={monitorCount} suffix="项" valueStyle={{ color: '#ef4444' }} prefix={<CrownOutlined />} />
          </Card>
        </Col>
        <Col span={4}>
          <Card size="small" className="hover-card" bodyStyle={{ padding: 14 }}>
            <Statistic title="优秀" value={excellent} suffix="项" valueStyle={{ color: '#10b981' }} prefix={<TrophyOutlined />} />
          </Card>
        </Col>
        <Col span={4}>
          <Card size="small" className="hover-card" bodyStyle={{ padding: 14 }}>
            <Statistic title="达标" value={compliant} suffix="项" valueStyle={{ color: '#5b6ef5' }} prefix={<AimOutlined />} />
          </Card>
        </Col>
        <Col span={4}>
          <Card size="small" className="hover-card" bodyStyle={{ padding: 14 }}>
            <Statistic title="待改进" value={needImprove} suffix="项" valueStyle={{ color: '#f59e0b' }} prefix={<MinusOutlined />} />
          </Card>
        </Col>
        <Col span={4}>
          <Card size="small" className="hover-card" bodyStyle={{ padding: 14 }}>
            <Statistic title="不达标" value={noncompliant} suffix="项" valueStyle={{ color: '#ef4444' }} prefix={<FallOutlined />} />
          </Card>
        </Col>
      </Row>

      {/* 维度分布图 */}
      <Card title="各维度平均得分" size="small" className="hover-card" style={{ marginBottom: 16 }}>
        <ReactECharts option={dimBarOption} style={{ height: 200 }} />
      </Card>

      {/* 指标列表 */}
      <Card
        title="考核指标明细"
        size="small"
        className="hover-card"
        extra={
          <Space>
            <Select
              value={dimension}
              onChange={setDimension}
              style={{ width: 140 }}
              options={[
                { value: '全部', label: '全部维度' },
                { value: '医疗质量', label: '医疗质量' },
                { value: '运营效率', label: '运营效率' },
                { value: '持续发展', label: '持续发展' },
                { value: '满意度评价', label: '满意度评价' },
                { value: '国家监测', label: '国家监测' },
              ]}
            />
            <Input
              placeholder="搜索指标名称/编码"
              prefix={<SearchOutlined />}
              value={search}
              onChange={e => setSearch(e.target.value)}
              style={{ width: 200 }}
              allowClear
            />
          </Space>
        }
      >
        <Table
          columns={columns}
          dataSource={filtered}
          rowKey="id"
          size="small"
          pagination={{ pageSize: 15, showSizeChanger: false, showTotal: t => `共 ${t} 项指标` }}
          scroll={{ x: 1000 }}
        />
      </Card>

      {/* 指标详情弹窗 */}
      <Modal
        title={detailModal ? `${detailModal.indicator_code} - ${detailModal.indicator_name}` : ''}
        open={!!detailModal}
        onCancel={() => { setDetailModal(null); setDetailData(null); }}
        footer={null}
        width={720}
      >
        {detailLoading || !detailData ? (
          <div style={{ textAlign: 'center', padding: 40 }}><Spin /></div>
        ) : (
          <div>
            <Row gutter={16} style={{ marginBottom: 16 }}>
              <Col span={6}>
                <Card size="small" bodyStyle={{ padding: 12 }}>
                  <Statistic title="当前值" value={detailData.current_value} suffix={detailData.unit} valueStyle={{ fontSize: 20 }} />
                </Card>
              </Col>
              <Col span={6}>
                <Card size="small" bodyStyle={{ padding: 12 }}>
                  <Statistic title="考核得分" value={detailData.score} suffix="/ 100" valueStyle={{ fontSize: 20, color: detailData.score >= 85 ? '#10b981' : '#5b6ef5' }} />
                </Card>
              </Col>
              <Col span={6}>
                <Card size="small" bodyStyle={{ padding: 12 }}>
                  <Statistic title="全国排名" value={detailData.rank_national} prefix="第" suffix="名" valueStyle={{ fontSize: 20, color: '#8b5cf6' }} />
                </Card>
              </Col>
              <Col span={6}>
                <Card size="small" bodyStyle={{ padding: 12 }}>
                  <Statistic title="省内排名" value={detailData.rank_province} prefix="第" suffix="名" valueStyle={{ fontSize: 20, color: '#f59e0b' }} />
                </Card>
              </Col>
            </Row>

            <Descriptions bordered column={2} size="small" style={{ marginBottom: 16 }}>
              <Descriptions.Item label="考核维度"><Tag color={dimensionColors[detailData.dimension]}>{detailData.dimension}</Tag></Descriptions.Item>
              <Descriptions.Item label="国家监测">{detailData.is_national_monitor ? <Badge status="error" text="是" /> : <Text type="secondary">否</Text>}</Descriptions.Item>
              <Descriptions.Item label="目标值">{detailData.target_value}</Descriptions.Item>
              <Descriptions.Item label="考核方向">{detailData.direction}</Descriptions.Item>
              <Descriptions.Item label="全国均值">{detailData.national_avg} {detailData.unit}</Descriptions.Item>
              <Descriptions.Item label="省级均值">{detailData.province_avg} {detailData.unit}</Descriptions.Item>
              <Descriptions.Item label="考核状态"><Tag color={statusColors[detailData.status]}>{detailData.status}</Tag></Descriptions.Item>
              <Descriptions.Item label="变化趋势">{trendIcons[detailData.trend]} {detailData.trend}</Descriptions.Item>
              <Descriptions.Item label="考核周期">{detailData.eval_period}</Descriptions.Item>
              <Descriptions.Item label="数据来源"><Space size={4}><DatabaseOutlined style={{ fontSize: 12 }} />{detailData.data_source}</Space></Descriptions.Item>
              <Descriptions.Item label="备注" span={2}>{detailData.remark}</Descriptions.Item>
            </Descriptions>

            {detailData.history && (
              <Card title="历史考核趋势" size="small">
                <ReactECharts option={{
                  tooltip: { trigger: 'axis' },
                  legend: { data: ['考核得分', '全国排名'], bottom: 0 },
                  grid: { left: 50, right: 50, top: 20, bottom: 40 },
                  xAxis: { type: 'category', data: detailData.history.map((h: any) => h.period) },
                  yAxis: [
                    { type: 'value', name: '得分', min: 60, max: 100, position: 'left' },
                    { type: 'value', name: '排名', inverse: true, position: 'right' },
                  ],
                  series: [
                    { name: '考核得分', type: 'line', smooth: true, data: detailData.history.map((h: any) => h.value), itemStyle: { color: '#5b6ef5' }, lineStyle: { width: 2 } },
                    { name: '全国排名', type: 'line', smooth: true, yAxisIndex: 1, data: detailData.history.map((h: any) => h.rank), itemStyle: { color: '#f59e0b' }, lineStyle: { width: 2, type: 'dashed' } },
                  ],
                }} style={{ height: 220 }} />
              </Card>
            )}
          </div>
        )}
      </Modal>
    </div>
  );
}
