from dataclasses import dataclass, asdict
import numpy as np

@dataclass(frozen=True)
class BagParameters:
    height: float=.254
    width: float=.254
    depth: float=.254
    soil_E: float=5e6
    soil_cap: float=500e3
    peak_strain: float=.15
    residual_ratio: float=.6
    soil_softening: float=.08
    lateral_ratio: float=.3
    bag_E: float=300e6
    bag_thickness: float=.0002
    bag_strength: float=15e6
    rupture_softening: float=.015
    bag_residual: float=0.
    confinement_factor: float=3.
    rupture: bool=True

    tape_rings: int=4
    tape_width: float=.0508
    tape_stiffness: float=0.  # N/m per unit hoop strain

    exponent: float=1.
    seating: float=0.

    def validate(self):
        if not all(np.isfinite(v) for v in asdict(self).values()):raise ValueError('All parameters must be finite.')
        for k in ['height','width','depth','soil_E','soil_cap','peak_strain','soil_softening','rupture_softening']:
            if getattr(self,k)<=0:raise ValueError(k+' must be positive.')
        for k in ['tape_width','tape_stiffness','tape_rings','bag_E','bag_thickness','bag_strength','lateral_ratio','confinement_factor']:
            if getattr(self,k)<0:raise ValueError(k+' must be nonnegative.')
        if not 0 <= self.seating < self.peak_strain or self.exponent < 1:
            raise ValueError('Seating must be below peak strain and loading exponent must be at least one.')
        if self.tape_rings != int(self.tape_rings):
            raise ValueError('Tape ring count must be an integer.')
        if not 0<self.peak_strain<1:raise ValueError('Peak strain must be between 0 and 1.')
        if not 0<=self.residual_ratio<=1 or not 0<=self.bag_residual<=1:raise ValueError('Residual fractions must be between 0 and 1.')

def loading_strain(e,p):
    span=p.peak_strain-p.seating
    return p.peak_strain*(np.maximum(e-p.seating,0)/span)**p.exponent


def response(p,strain):
    p.validate();e=np.asarray(strain,dtype=float)
    if np.any(~np.isfinite(e)) or np.any(e<0) or np.any(e>=1):raise ValueError('Strain must be finite and between 0 and 1.')
    u=loading_strain(np.minimum(e,p.peak_strain),p)
    pre=p.soil_E*u/(1+p.soil_E*u/p.soil_cap)
    qp=p.soil_E*p.peak_strain/(1+p.soil_E*p.peak_strain/p.soil_cap)
    post=qp*(p.residual_ratio+(1-p.residual_ratio)*np.exp(-np.maximum(e-p.peak_strain,0)/p.soil_softening))
    soil=np.where(e<=p.peak_strain,pre,post);lateral=p.lateral_ratio*e;trial=p.bag_E*lateral
    if p.rupture and p.bag_E*p.lateral_ratio>0:
        er=p.bag_strength/(p.bag_E*p.lateral_ratio)
        after=p.bag_strength*(p.bag_residual+(1-p.bag_residual)*np.exp(-np.maximum(e-er,0)/p.rupture_softening))
        bag=np.where(e<=er,trial,after)
    else:bag=trial
    radius=p.width*p.depth/(p.width+p.depth)
    # Average over initial height. Overlapping layers add linearly.
    tape_pressure=(p.tape_rings*p.tape_width/p.height)*p.tape_stiffness*lateral/radius
    wall_pressure=p.bag_thickness*bag/radius
    pressure=wall_pressure+tape_pressure;extra=p.confinement_factor*pressure
    return dict(strain=e,shortening_m=e*p.height,soil_stress_Pa=soil,bag_contribution_Pa=p.confinement_factor*wall_pressure,tape_contribution_Pa=p.confinement_factor*tape_pressure,tape_pressure_Pa=tape_pressure,confinement_Pa=pressure,stress_Pa=soil+extra,force_N=(soil+extra)*p.width*p.depth,lateral_strain=lateral,bag_stress_Pa=bag)

def corrected_test(position_in,load_lbf,contact_mm=0.,tare_N=0.,compliance_mm_kN=0.):
    x=np.asarray(position_in,dtype=float);f=np.asarray(load_lbf,dtype=float)*4.4482216152605-tare_N
    if len(x)==0 or len(x)!=len(f) or not np.all(np.isfinite(x)) or not np.all(np.isfinite(f)):raise ValueError('Invalid test arrays.')
    if compliance_mm_kN<0:raise ValueError('Compliance must be nonnegative.')
    return (x-x[0])*25.4-contact_mm-compliance_mm_kN*f/1000,f
