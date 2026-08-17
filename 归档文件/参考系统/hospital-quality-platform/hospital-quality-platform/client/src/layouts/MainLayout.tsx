import { useEffect, useState } from 'react';
import { Layout, Menu, Select, Tag, Space, Avatar, Badge } from 'antd';
import {
  DashboardOutlined,
  AlertOutlined,
  MedicineBoxOutlined,
  AuditOutlined,
  FileTextOutlined,
  ScissorOutlined,
  ExperimentOutlined,
  BarChartOutlined,
  HomeOutlined,
  BellOutlined,
  UserOutlined,
  SolutionOutlined,
  DollarOutlined,
  ProfileOutlined,
  FileSearchOutlined,
  FileProtectOutlined,
  ReadOutlined,
  MobileOutlined,
  BulbOutlined,
  WarningOutlined,
  SafetyCertificateOutlined,
  TrophyOutlined,
  PieChartOutlined,
  BugOutlined,
  RadarChartOutlined,
  GlobalOutlined,
  FundProjectionScreenOutlined,
} from '@ant-design/icons';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { useHospitalStore } from '../stores/hospital';

const { Header, Sider, Content } = Layout;

const levelColors: Record<string, string> = {
  '三甲': 'level-tag-sanjia',
  '二甲': 'level-tag-erjia',
  '医共体': 'level-tag-yigongti',
};

const menuItems = [
  {
    key: '/dashboard',
    icon: <DashboardOutlined />,
    label: '质控驾驶舱',
  },
  {
    key: '/indicators',
    icon: <BarChartOutlined />,
    label: '指标监控',
  },
  {
    key: '/alerts',
    icon: <AlertOutlined />,
    label: '预警管理',
  },
  {
    key: 'medical-quality',
    icon: <MedicineBoxOutlined />,
    label: '医疗质量管理',
    children: [
      { key: '/medical-quality/core-systems', icon: <AuditOutlined />, label: '核心制度' },
      { key: '/medical-quality/ward-rounds', icon: <HomeOutlined />, label: '三级查房' },
      { key: '/medical-quality/records', icon: <FileTextOutlined />, label: '病历质量' },
      { key: '/medical-quality/surgeries', icon: <ScissorOutlined />, label: '手术管理' },
      { key: '/medical-quality/drug-usage', icon: <ExperimentOutlined />, label: '合理用药' },
    ],
  },
  {
    key: 'medical-admin',
    icon: <SolutionOutlined />,
    label: '医务管理',
    children: [
      { key: '/medical-admin/module/1', icon: <FileProtectOutlined />, label: '医政管理' },
      { key: '/medical-admin/module/2', icon: <AuditOutlined />, label: '医疗质量管理' },
      { key: '/medical-admin/module/3', icon: <ExperimentOutlined />, label: '医疗技术管理' },
      { key: '/medical-admin/module/4', icon: <ReadOutlined />, label: '培训考试管理' },
      { key: '/medical-admin/module/5', icon: <MobileOutlined />, label: '医务管理移动端' },
      { key: '/medical-admin/module/6', icon: <BulbOutlined />, label: '智能简报' },
    ],
  },
  {
    key: 'medical-safety',
    icon: <SafetyCertificateOutlined />,
    label: '医疗安全管理',
    children: [
      { key: '/medical-safety/module/1', icon: <AlertOutlined />, label: '不良事件管理' },
      { key: '/medical-safety/module/2', icon: <WarningOutlined />, label: '医疗纠纷管理' },
      { key: '/medical-safety/module/3', icon: <SafetyCertificateOutlined />, label: '医疗风险管理' },
    ],
  },
  {
    key: 'insurance-drg',
    icon: <DollarOutlined />,
    label: '医保DRG',
    children: [
      { key: '/insurance-drg/overview', icon: <BarChartOutlined />, label: '概览分析' },
      { key: '/insurance-drg/groups', icon: <PieChartOutlined />, label: '病组分析' },
    ],
  },
  {
    key: 'homepage-qc',
    icon: <ProfileOutlined />,
    label: '病案首页质控',
    children: [
      { key: '/homepage-qc/overview', icon: <AuditOutlined />, label: '质控概览' },
      { key: '/homepage-qc/defects', icon: <BugOutlined />, label: '缺陷分析' },
    ],
  },
  {
    key: 'record-connotation',
    icon: <FileSearchOutlined />,
    label: '病历内涵质控',
    children: [
      { key: '/record-connotation/overview', icon: <ReadOutlined />, label: '质控概览' },
      { key: '/record-connotation/dimensions', icon: <RadarChartOutlined />, label: '维度分析' },
    ],
  },
  {
    key: 'accreditation',
    icon: <TrophyOutlined />,
    label: '等级评审',
    children: [
      { key: '/accreditation/overview', icon: <TrophyOutlined />, label: '评审概览' },
      { key: '/accreditation/indicators', icon: <FileSearchOutlined />, label: '评审指标' },
    ],
  },
  {
    key: 'ph-assessment',
    icon: <FundProjectionScreenOutlined />,
    label: '三级公立医院考核',
    children: [
      { key: '/ph-assessment/overview', icon: <TrophyOutlined />, label: '考核概览' },
      { key: '/ph-assessment/indicators', icon: <FileSearchOutlined />, label: '指标详情' },
    ],
  },
];

function getOpenKeys(pathname: string): string[] {
  const keys: string[] = [];
  if (pathname.includes('medical-quality')) keys.push('medical-quality');
  if (pathname.includes('medical-admin')) keys.push('medical-admin');
  if (pathname.includes('medical-safety')) keys.push('medical-safety');
  if (pathname.includes('insurance-drg')) keys.push('insurance-drg');
  if (pathname.includes('homepage-qc')) keys.push('homepage-qc');
  if (pathname.includes('record-connotation')) keys.push('record-connotation');
  if (pathname.includes('accreditation')) keys.push('accreditation');
  if (pathname.includes('ph-assessment')) keys.push('ph-assessment');
  return keys;
}

export default function MainLayout() {
  const location = useLocation();
  const navigate = useNavigate();
  const { hospitals, currentHospitalId, fetchHospitals, setHospital } = useHospitalStore();
  const [openKeys, setOpenKeys] = useState<string[]>(() => getOpenKeys(location.pathname));

  useEffect(() => {
    fetchHospitals();
  }, [fetchHospitals]);

  useEffect(() => {
    const newKeys = getOpenKeys(location.pathname);
    setOpenKeys(prev => Array.from(new Set([...prev, ...newKeys])));
  }, [location.pathname]);

  const current = hospitals.find(h => h.id === currentHospitalId);

  const allLeafKeys = menuItems.flatMap(m =>
    m.children ? m.children.map(c => c.key) : [m.key]
  );
  const selectedKey = allLeafKeys.find(k => k.startsWith('/') && location.pathname === k) || '/dashboard';

  return (
    <Layout style={{ minHeight: '100vh' }}>
      <Sider width={240} breakpoint="lg" collapsedWidth={0}>
        <div style={{
          padding: '22px 16px', display: 'flex', flexDirection: 'column',
          alignItems: 'center', justifyContent: 'center', gap: 6,
          borderBottom: '1px solid rgba(129, 140, 248, 0.10)',
          background: 'linear-gradient(135deg, rgba(99, 102, 241, 0.12), transparent)',
          position: 'relative', zIndex: 1,
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <SafetyCertificateOutlined style={{ fontSize: 22, color: '#818cf8' }} />
            <span style={{ fontSize: 15, fontWeight: 700, color: '#fff', letterSpacing: 0.5 }}>医院全面质量管理平台</span>
          </div>
          <span style={{ fontSize: 10, color: 'rgba(199, 210, 254, 0.35)', letterSpacing: 1.5, textTransform: 'uppercase' }}>
            Hospital Quality Management
          </span>
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[selectedKey]}
          openKeys={openKeys}
          onOpenChange={(keys) => setOpenKeys(keys as string[])}
          items={menuItems}
          onClick={({ key }) => navigate(key)}
          style={{ borderRight: 0, marginTop: 8, padding: '0 0 16px', position: 'relative', zIndex: 1 }}
        />
        <div style={{
          position: 'absolute', bottom: 0, left: 0, right: 0,
          padding: '12px 16px', borderTop: '1px solid rgba(129, 140, 248, 0.08)',
          fontSize: 11, color: 'rgba(199, 210, 254, 0.25)', textAlign: 'center',
          zIndex: 1,
        }}>
          医谷数据云南有限公司 · v2.0
        </div>
      </Sider>
      <Layout>
        <Header style={{
          padding: '0 24px', display: 'flex', alignItems: 'center',
          justifyContent: 'space-between',
          boxShadow: '0 1px 3px rgba(30, 41, 59, 0.03)',
          position: 'sticky', top: 0, zIndex: 10,
          borderBottom: '1px solid #f1f5f9',
        }}>
          <Space size="large">
            <Select
              value={currentHospitalId}
              onChange={setHospital}
              style={{ width: 240 }}
              loading={hospitals.length === 0}
              options={hospitals.map(h => ({
                value: h.id,
                label: (
                  <Space>
                    <Tag className={levelColors[h.level]} style={{ margin: 0, fontSize: 11 }}>{h.level}</Tag>
                    {h.name}
                  </Space>
                ),
              }))}
            />
            {current && (
              <Space size="small" style={{ color: '#64748b', fontSize: 13 }}>
                <span>{current.type}</span>
                <span style={{ color: '#cbd5e1' }}>|</span>
                <span>{current.bed_count} 张床位</span>
              </Space>
            )}
          </Space>
          <Space size="middle">
            <Badge count={3} size="small">
              <BellOutlined style={{ fontSize: 18, color: '#64748b' }} />
            </Badge>
            <Space size="small">
              <Avatar size="small" icon={<UserOutlined />} style={{ background: 'linear-gradient(135deg, #5b6ef5, #8b5cf6)' }} />
              <span style={{ fontSize: 13, color: '#1e293b', fontWeight: 500 }}>质控管理员</span>
            </Space>
          </Space>
        </Header>
        <Content style={{ margin: 0, padding: 24, minHeight: 280, background: '#f1f5f9' }}>
          <Outlet />
        </Content>
      </Layout>
    </Layout>
  );
}
