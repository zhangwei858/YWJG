import { Routes, Route, Navigate } from 'react-router-dom';
import MainLayout from './layouts/MainLayout';
import Dashboard from './pages/Dashboard';
import CoreSystems from './pages/MedicalQuality/CoreSystems';
import WardRounds from './pages/MedicalQuality/WardRounds';
import MedicalRecords from './pages/MedicalQuality/MedicalRecords';
import Surgeries from './pages/MedicalQuality/Surgeries';
import DrugUsage from './pages/MedicalQuality/DrugUsage';
import Indicators from './pages/Dashboard/Indicators';
import Alerts from './pages/Dashboard/Alerts';
import ModuleDetail from './pages/MedicalAdmin/ModuleDetail';
import InsuranceDRG from './pages/InsuranceDRG';
import DRGGroups from './pages/InsuranceDRG/Groups';
import HomepageQC from './pages/HomepageQC';
import HomepageQCDefects from './pages/HomepageQC/Defects';
import RecordConnotation from './pages/RecordConnotation';
import RecordDimensions from './pages/RecordConnotation/Dimensions';
import Accreditation from './pages/Accreditation';
import AccreditationIndicators from './pages/Accreditation/Indicators';
import PHAssessmentOverview from './pages/PHAssessment';
import PHAssessmentIndicators from './pages/PHAssessment/Indicators';

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<MainLayout />}>
        <Route index element={<Navigate to="/dashboard" replace />} />
        <Route path="dashboard" element={<Dashboard />} />
        <Route path="indicators" element={<Indicators />} />
        <Route path="alerts" element={<Alerts />} />
        <Route path="medical-quality/core-systems" element={<CoreSystems />} />
        <Route path="medical-quality/ward-rounds" element={<WardRounds />} />
        <Route path="medical-quality/records" element={<MedicalRecords />} />
        <Route path="medical-quality/surgeries" element={<Surgeries />} />
        <Route path="medical-quality/drug-usage" element={<DrugUsage />} />
        {/* 医务管理 - 旗舰版 */}
        <Route path="medical-admin" element={<Navigate to="/medical-admin/module/1" replace />} />
        <Route path="medical-admin/module/:index" element={<ModuleDetail version="flagship" />} />
        {/* 医疗安全管理 */}
        <Route path="medical-safety" element={<Navigate to="/medical-safety/module/1" replace />} />
        <Route path="medical-safety/module/:index" element={<ModuleDetail version="safety" />} />
        {/* 医保DRG */}
        <Route path="insurance-drg" element={<Navigate to="/insurance-drg/overview" replace />} />
        <Route path="insurance-drg/overview" element={<InsuranceDRG />} />
        <Route path="insurance-drg/groups" element={<DRGGroups />} />
        {/* 病案首页质控 */}
        <Route path="homepage-qc" element={<Navigate to="/homepage-qc/overview" replace />} />
        <Route path="homepage-qc/overview" element={<HomepageQC />} />
        <Route path="homepage-qc/defects" element={<HomepageQCDefects />} />
        {/* 病历内涵质控 */}
        <Route path="record-connotation" element={<Navigate to="/record-connotation/overview" replace />} />
        <Route path="record-connotation/overview" element={<RecordConnotation />} />
        <Route path="record-connotation/dimensions" element={<RecordDimensions />} />
        {/* 医院等级评审 */}
        <Route path="accreditation" element={<Navigate to="/accreditation/overview" replace />} />
        <Route path="accreditation/overview" element={<Accreditation />} />
        <Route path="accreditation/indicators" element={<AccreditationIndicators />} />
        {/* 三级公立医院绩效考核 */}
        <Route path="ph-assessment" element={<Navigate to="/ph-assessment/overview" replace />} />
        <Route path="ph-assessment/overview" element={<PHAssessmentOverview />} />
        <Route path="ph-assessment/indicators" element={<PHAssessmentIndicators />} />
      </Route>
    </Routes>
  );
}
