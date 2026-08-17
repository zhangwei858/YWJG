import { useEffect, useState } from 'react';
import { Card, Table, Tag, Segmented, Button, Modal, Form, Input, Select, Space, Typography, message, Row, Col, Statistic } from 'antd';
import { ExclamationCircleOutlined, CheckCircleOutlined, ClockCircleOutlined, BellOutlined } from '@ant-design/icons';
import { useHospitalStore } from '../../stores/hospital';
import { apiAlerts, apiHandleAlert } from '../../services/api';

const { Text, Paragraph } = Typography;

const levelColors: Record<string, string> = {
  '红色': '#ef4444', '橙色': '#f59e0b', '黄色': '#f59e0b',
};
const levelBg: Record<string, string> = {
  '红色': 'alert-red', '橙色': 'alert-orange', '黄色': 'alert-yellow',
};
const statusColors: Record<string, string> = {
  '未处理': 'error', '处理中': 'processing', '已关闭': 'default',
};

export default function Alerts() {
  const { currentHospitalId } = useHospitalStore();
  const [alerts, setAlerts] = useState<any[]>([]);
  const [status, setStatus] = useState('全部');
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [currentAlert, setCurrentAlert] = useState<any>(null);
  const [form] = Form.useForm();

  const fetchData = () => {
    setLoading(true);
    apiAlerts(currentHospitalId, status).then(setAlerts).finally(() => setLoading(false));
  };

  useEffect(() => { fetchData(); }, [currentHospitalId, status]);

  const pending = alerts.filter(a => a.status === '未处理').length;
  const processing = alerts.filter(a => a.status === '处理中').length;
  const closed = alerts.filter(a => a.status === '已关闭').length;

  const openHandle = (record: any) => {
    setCurrentAlert(record);
    form.resetFields();
    setModalOpen(true);
  };

  const handleOk = async () => {
    try {
      const values = await form.validateFields();
      await apiHandleAlert(currentAlert.id, values.handler, values.status);
      message.success('预警处理成功');
      setModalOpen(false);
      fetchData();
    } catch (e) { /* validation error */ }
  };

  const columns = [
    {
      title: '级别', dataIndex: 'level', key: 'level', width: 80,
      render: (l: string) => <Tag color={levelColors[l]} style={{ fontWeight: 600 }}>{l}</Tag>,
    },
    { title: '预警标题', dataIndex: 'title', key: 'title', width: 200,
      render: (t: string, r: any) => (
        <div className={levelBg[r.level]} style={{ padding: '6px 10px', borderRadius: 4 }}>
          <Text strong>{t}</Text>
        </div>
      ) },
    { title: '预警内容', dataIndex: 'message', key: 'message',
      render: (m: string) => <Text type="secondary" style={{ fontSize: 13 }}>{m}</Text> },
    { title: '科室', dataIndex: 'dept_name', key: 'dept', width: 120,
      render: (d: string) => d || '-' },
    { title: '关联指标', dataIndex: 'indicator_name', key: 'indicator', width: 150,
      render: (i: string) => i ? <Tag>{i}</Tag> : '-' },
    { title: '状态', dataIndex: 'status', key: 'status', width: 100,
      render: (s: string) => <Tag color={statusColors[s]}>{s}</Tag> },
    { title: '处理人', dataIndex: 'handler', key: 'handler', width: 90,
      render: (h: string) => h || '-' },
    { title: '创建时间', dataIndex: 'created_at', key: 'created', width: 150,
      render: (t: string) => <Text type="secondary" style={{ fontSize: 12 }}>{t}</Text> },
    {
      title: '操作', key: 'action', width: 100, fixed: 'right' as const,
      render: (_: any, r: any) => (
        <Button type="link" size="small" disabled={r.status === '已关闭'} onClick={() => openHandle(r)}>
          {r.status === '未处理' ? '处理' : '更新'}
        </Button>
      ),
    },
  ];

  return (
    <div className="page-container">
      <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
        <Col xs={24} sm={8}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #fef2f2, #fee2e2)' }}>
            <Statistic title="未处理" value={pending} prefix={<ExclamationCircleOutlined />} valueStyle={{ color: '#ef4444' }} />
          </Card>
        </Col>
        <Col xs={24} sm={8}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #eef2ff, #e0e7ff)' }}>
            <Statistic title="处理中" value={processing} prefix={<ClockCircleOutlined />} valueStyle={{ color: '#0958d9' }} />
          </Card>
        </Col>
        <Col xs={24} sm={8}>
          <Card bordered={false} style={{ background: 'linear-gradient(135deg, #ecfdf5, #d1fae5)' }}>
            <Statistic title="已关闭" value={closed} prefix={<CheckCircleOutlined />} valueStyle={{ color: '#10b981' }} />
          </Card>
        </Col>
      </Row>

      <Card
        title={<Space><BellOutlined /> 预警管理</Space>}
        extra={
          <Segmented
            value={status}
            onChange={(v) => setStatus(v as string)}
            options={['全部', '未处理', '处理中', '已关闭']}
          />
        }
      >
        <Table
          columns={columns}
          dataSource={alerts}
          rowKey="id"
          loading={loading}
          pagination={{ pageSize: 15, showSizeChanger: true, showTotal: (t) => `共 ${t} 条` }}
          size="middle"
          scroll={{ x: 1200 }}
        />
      </Card>

      <Modal
        title="处理预警"
        open={modalOpen}
        onOk={handleOk}
        onCancel={() => setModalOpen(false)}
        okText="提交"
        cancelText="取消"
      >
        {currentAlert && (
          <div style={{ marginBottom: 16 }}>
            <div className={levelBg[currentAlert.level]} style={{ padding: 12, borderRadius: 6, marginBottom: 12 }}>
              <Space>
                <Tag color={levelColors[currentAlert.level]}>{currentAlert.level}</Tag>
                <Text strong>{currentAlert.title}</Text>
              </Space>
              <Paragraph type="secondary" style={{ margin: '8px 0 0', fontSize: 13 }}>
                {currentAlert.message}
              </Paragraph>
            </div>
          </div>
        )}
        <Form form={form} layout="vertical">
          <Form.Item name="handler" label="处理人" rules={[{ required: true, message: '请输入处理人' }]}>
            <Input placeholder="请输入处理人姓名" />
          </Form.Item>
          <Form.Item name="status" label="处理状态" rules={[{ required: true }]}>
            <Select options={[
              { value: '处理中', label: '处理中' },
              { value: '已关闭', label: '已关闭' },
            ]} />
          </Form.Item>
          <Form.Item name="remark" label="处理说明">
            <Input.TextArea rows={3} placeholder="请输入处理措施和说明" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
