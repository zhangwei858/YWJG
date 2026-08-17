import { create } from 'zustand';
import { apiHospitals, Hospital } from '../services/api';

interface HospitalState {
  hospitals: Hospital[];
  currentHospitalId: number;
  loading: boolean;
  fetchHospitals: () => Promise<void>;
  setHospital: (id: number) => void;
}

export const useHospitalStore = create<HospitalState>((set, get) => ({
  hospitals: [],
  currentHospitalId: 1,
  loading: false,
  fetchHospitals: async () => {
    if (get().hospitals.length > 0) return;
    set({ loading: true });
    try {
      const hospitals = await apiHospitals();
      set({ hospitals, loading: false });
    } catch (e) {
      set({ loading: false });
    }
  },
  setHospital: (id: number) => set({ currentHospitalId: id }),
}));
