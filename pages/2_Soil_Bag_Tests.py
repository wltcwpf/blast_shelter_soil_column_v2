from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
import csv,io,json
from dataclasses import asdict
import numpy as np
import plotly.graph_objects as go
import streamlit as st
# BEGIN bundled model and guide (refresh with bundle_page.py)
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

"""Interactive explanations of empirical soil-bag model parameters."""
from dataclasses import replace
import numpy as np

import plotly.graph_objects as go
import streamlit as st


def soil_stress(e,p):
    u=loading_strain(np.minimum(e,p.peak_strain),p)
    loading=p.soil_E*u/(1+p.soil_E*u/p.soil_cap)
    peak=p.soil_E*p.peak_strain/(1+p.soil_E*p.peak_strain/p.soil_cap)
    after=peak*(p.residual_ratio+(1-p.residual_ratio)*np.exp(-np.maximum(e-p.peak_strain,0)/p.soil_softening))
    return np.where(e<=p.peak_strain,loading,after),peak


def readable_plot(fig):
    """Apply large, high-contrast typography to instructional plots."""
    fig.update_layout(
        font=dict(family='Arial, sans-serif',size=19,color='#172033'),
        xaxis=dict(title_font=dict(size=21),tickfont=dict(size=17),automargin=True),
        yaxis=dict(title_font=dict(size=21),tickfont=dict(size=17),automargin=True),
        legend=dict(font=dict(size=17),orientation='h',y=-.24,x=0),
        margin=dict(l=95,r=55,t=95,b=165),
        hoverlabel=dict(font_size=18),
    )
    for annotation in fig.layout.annotations:
        annotation.update(font=dict(size=19,color=annotation.font.color or '#172033'),
                          bgcolor='rgba(255,255,255,0.94)',borderpad=5)
    return fig


def render_soil_parameters(p):
    st.subheader('1. Read the soil response curve')
    st.markdown('The soil contribution first rises with compression, reaches a prescribed peak, and then decreases toward a residual resistance. The following plots isolate this soil contribution so that each parameter can be read directly. Bag confinement is added in the later steps.')
    limit=min(.99,max(.25,p.peak_strain+3*p.soil_softening))
    e=np.linspace(0,limit,800)
    q,qp=soil_stress(e,p);qr=p.residual_ratio*qp
    fig=go.Figure()
    fig.add_trace(go.Scatter(x=e*100,y=q/1000,name='Soil contribution',line=dict(color='#2563eb',width=3)))
    fig.add_hline(y=qr/1000,line_dash='dash',line_color='#16a34a',annotation_text='Residual level Rₛ qₚ',annotation_position='bottom right')
    fig.add_trace(go.Scatter(x=[p.peak_strain*100],y=[qp/1000],mode='markers',marker=dict(size=10,color='#dc2626'),name='Soil peak'))
    fig.add_annotation(x=p.peak_strain*100,y=qp/1000,text='Peak: (εₚ, qₚ)',showarrow=True,ax=60,ay=-55)
    fig.add_vline(x=p.peak_strain*100,line_dash='dot',line_color='#dc2626')
    es=p.peak_strain+p.soil_softening
    if es<=limit:
        qs=qr+(qp-qr)*np.exp(-1)
        fig.add_trace(go.Scatter(x=[es*100],y=[qs/1000],mode='markers',marker=dict(size=9,color='#9333ea'),name='One softening scale (sₛ)'))
        fig.add_annotation(x=es*100,y=qs/1000,text='εₚ + sₛ<br>63.2% of drop completed',showarrow=True,ax=80,ay=-80)
        fig.add_shape(type='line',x0=p.peak_strain*100,x1=es*100,y0=qr/1000,y1=qr/1000,line=dict(color='#9333ea',width=5))
        fig.add_annotation(x=(p.peak_strain+es)*50,y=qr/1000,text='← sₛ →',showarrow=False,yshift=18,font=dict(color='#9333ea'))
    fig.update_layout(height=650,xaxis_title='Axial compression strain (%)',yaxis_title='Soil axial stress contribution (kPa)',margin=dict(t=65),legend=dict(orientation='h',y=-.25))
    st.plotly_chart(readable_plot(fig),width='stretch')
    st.caption('This illustration may extend beyond the simulation range to show the softening trend. It stops below 100% compression. The total soil–bag peak can differ from the soil peak shown here.')
    st.markdown(f'''| Parameter | Physical interpretation | Current value |
|---|---|---|
| n — loading exponent | Controls how quickly resistance builds after the offset | {p.exponent:.3g} |
| d — mobilization offset | Shortening before the soil contributes | {p.seating*p.height*1000:.3g} mm |
| β — lateral expansion ratio | Sideways strain per unit of axial compression | {p.lateral_ratio:.3g} |
| Eₛ — soil stiffness scale | A higher value raises the stress at the same mobilized strain | {p.soil_E/1e6:.3g} MPa |
| q꜀ — loading-curve stress scale | Asymptote of the loading branch if it were continued without softening | {p.soil_cap/1000:.3g} kPa |
| εₚ — strain at soil peak | Compression strain where the soil curve switches to softening | {p.peak_strain*100:.3g}% |
| qₚ — calculated soil peak stress | Loading stress evaluated at εₚ | {qp/1000:.3g} kPa |
| Rₛ — residual soil fraction | Fraction of peak stress approached after softening | {p.residual_ratio*100:.3g}% |
| sₛ — softening strain scale | Additional strain over which 63.2% of the peak-to-residual drop occurs | {p.soil_softening*100:.3g} percentage points |''')
    if p.residual_ratio==1:
        st.caption('With residual fraction equal to 100%, the soil curve stays at its peak after εₚ, so there is no softening drop.')
    if es>limit:
        st.caption('The point εₚ + sₛ falls beyond the illustrated strain range and is not marked.')
    st.subheader('When does the soil start resisting, and how quickly?')
    peak_mm=p.height*p.peak_strain*1000
    d=p.height*p.seating*1000
    st.markdown(f'**Offset d sets the starting point.** The soil starts contributing after **{d:.3g} mm** of shortening. The bag can stretch before then. The offset can reflect loose packing or seating in the testing machine; the load record alone cannot separate them.')
    st.markdown('**Exponent n sets the shape.** The model uses an effective strain **u** to represent how much compression mobilizes soil resistance. Halfway from the offset to the peak, n = 1 mobilizes half the peak strain, while n = 2 mobilizes one quarter. The stress follows a nonlinear relation, so its percentages differ.')
    x=np.linspace(0,p.peak_strain,501)
    alt_n=2 if p.exponent==1 else 1
    alt_d=0 if d else .2*peak_mm
    curves=[(p,'Current settings','#172033','solid'),
            (replace(p,exponent=alt_n),f'Change only n to {alt_n}','#007e83','dash'),
            (replace(p,seating=alt_d/(1000*p.height)),f'Change only d to {alt_d:.3g} mm','#c15016','dot')]
    fig=go.Figure()
    for case,label,color,dash in curves:
        fig.add_trace(go.Scatter(x=x*p.height*1000,y=soil_stress(x,case)[0]/1000,
            name=label,line=dict(color=color,width=3,dash=dash)))
    fig.update_layout(height=530,xaxis_title='Shortening (mm)',yaxis_title='Soil stress (kPa)')
    st.plotly_chart(readable_plot(fig),width='stretch')
    st.caption(f'Current n = {p.exponent:.3g}, d = {d:.3g} mm. All three curves reach the same soil peak at {peak_mm:.3g} mm and {qp/1000:.3g} kPa. Each comparison changes just one input.')
    st.markdown('**Loading equation.** Divide shortening by initial height H to obtain compression strain ε. Subtract the offset strain ε₀, then express the remaining compression as a fraction of the distance to the peak. Raising that fraction to n gives the fraction of peak strain mobilized.')
    st.latex(r'\varepsilon_0=d/H,\quad u=\varepsilon_p\left(\frac{\max(0,\varepsilon-\varepsilon_0)}{\varepsilon_p-\varepsilon_0}\right)^n,\quad q_s=\frac{E_s u}{1+E_s u/q_c}\quad (\varepsilon\leq\varepsilon_p)')
    st.markdown('At peak strain, u equals the peak strain. With zero offset and n = 1, the stiffness scale equals the initial soil tangent modulus. For the calibrated curves it is an effective scale.')
    st.markdown('**After the peak.** The curve approaches Rₛqₚ. A smaller sₛ produces a sharper load decrease; a larger value spreads the decrease over more compression. Strain scale is an absolute strain increment: a scale of 8% means eight percentage points after the peak.')
    st.latex(r'q_s=q_p\left[R_s+(1-R_s)e^{-(\varepsilon-\varepsilon_p)/s_s}\right]\quad(\varepsilon>\varepsilon_p)')
    st.write(f'For the current height of {p.height*1000:.0f} mm, the prescribed soil peak occurs at {p.height*p.peak_strain*1000:.2f} mm shortening. The residual soil stress approaches {qr/1000:.2f} kPa.')
    st.subheader('How the loading stress scale changes the curve')
    fig=go.Figure()
    loading_e=np.linspace(0,min(.99,max(.25,2*p.peak_strain)),400)
    for factor,color in [(.5,'#0891b2'),(1,'#2563eb'),(2,'#ea580c')]:
        cap=p.soil_cap*factor
        u=loading_strain(loading_e,p)
        y=p.soil_E*u/(1+p.soil_E*u/cap)
        fig.add_trace(go.Scatter(x=loading_e*100,y=y/1000,name=f'q꜀ = {cap/1000:.3g} kPa',line=dict(color=color,width=3 if factor==1 else 2)))
    fig.add_hline(y=p.soil_cap/1000,line_dash='dash',annotation_text='Current q꜀: loading asymptote')
    fig.add_vline(x=p.peak_strain*100,line_dash='dot',annotation_text='εₚ: softening begins')
    fig.update_layout(height=540,xaxis_title='Axial compression strain (%)',yaxis_title='Loading-branch stress (kPa)',legend=dict(orientation='h',y=-.25))
    st.plotly_chart(readable_plot(fig),width='stretch')
    st.caption('These are loading-branch illustrations with Eₛ and εₚ fixed. Their continuation beyond εₚ shows the mathematical loading trend; the actual model uses its softening equation there.')
    st.subheader('Lateral expansion and its connection to Poisson’s ratio')
    st.markdown('The effective lateral expansion ratio β prescribes how much the specimen expands sideways as it shortens. For example, β = 0.30 assigns 3% lateral expansion to 10% axial compression.')
    st.latex(r'\varepsilon_l=\beta\varepsilon')
    fig=go.Figure()
    x=np.linspace(0,min(.99,max(.15,p.peak_strain)),150)
    for value,color in [(0.,'#94a3b8'),(p.lateral_ratio,'#2563eb'),(p.lateral_ratio*1.5 if p.lateral_ratio>0 else .3,'#ea580c')]:
        fig.add_trace(go.Scatter(x=x*100,y=value*x*100,name=f'β = {value:.3g}',line=dict(color=color)))
    fig.update_layout(height=500,xaxis_title='Axial compression strain (%)',yaxis_title='Lateral expansion strain (%)',legend=dict(orientation='h',y=-.25))
    st.plotly_chart(readable_plot(fig),width='stretch')
    st.markdown('In small-strain unconfined uniaxial elasticity, this positive expansion-to-compression ratio equals Poisson’s ratio ν. In the bag, lateral confinement develops and sand can compact or dilate as it deforms. Here β is an editable effective constant; the model prescribes lateral expansion rather than solving it from the evolving stress state. Increasing β mobilizes bag tension more quickly and reaches the specified bag tensile strength at a smaller axial strain when damage is enabled.')

FITTED_PRESETS = [{'E': 15.384159,
  'after': 1.495651,
  'before': 9.952122,
  'cap': 709.281595,
  'ep': 12.431,
  'n': 1.361698,
  'peak_kN': 37.095055,
  'res': 0.0,
  'seat': 5.237514,
  'soft': 15.62915,
  'travel_mm': 31.57474},
 {'E': 19.276005,
  'after': 1.152545,
  'before': 15.516443,
  'cap': 885.982841,
  'ep': 13.133,
  'n': 1.733906,
  'peak_kN': 45.469721,
  'res': 0.0,
  'seat': 1.023181,
  'soft': 11.091704,
  'travel_mm': 33.35782},
 {'E': 42.365003,
  'after': 1.11595,
  'before': 15.161411,
  'cap': 709.611248,
  'ep': 12.359,
  'n': 2.259308,
  'peak_kN': 42.918666,
  'res': 73.019295,
  'seat': 0.0,
  'soft': 0.05,
  'travel_mm': 31.39186},
 {'E': 11.450065,
  'after': 1.288417,
  'before': 13.39975,
  'cap': 778.222369,
  'ep': 23.773,
  'n': 5.264929,
  'peak_kN': 40.101163,
  'res': 0.0,
  'seat': 0.0,
  'soft': 10.196456,
  'travel_mm': 60.38342},
 {'E': 12.156905,
  'after': 1.101611,
  'before': 17.184431,
  'cap': 898.355392,
  'ep': 24.991,
  'n': 3.806653,
  'peak_kN': 43.744701,
  'res': 82.082733,
  'seat': 0.0,
  'soft': 2.784152,
  'travel_mm': 63.47714}]
# END bundled model and guide
st.set_page_config(page_title='Soil–bag compression tests',layout='wide')
st.title('Soil–bag compression and test comparison')
st.markdown('Compress a rectangular soil specimen inside a bag and compare its predicted response with the five supplied tests. Soil compression mobilizes bag tension and confinement. Soil softening and optional bag rupture allow the total resistance to decline.')
st.info('Test setup: KEVIDKO Solex natural kraft paper bag with rope handles, nominally 10 × 10 × 10 in (254 mm per side). Four single rings of 2 in Gorilla duct tape sit side by side around the bag, covering 8 of 10 inches of its height.')
st.caption('Black or silver tape was used; color by test was not recorded here. The listed 100 gsm paper was a different supplier’s option. Soil and paper properties are illustrative. Use measured filled dimensions when available.')
manifest=json.loads((ROOT/'data/manifest.json').read_text());labels=[x['label'] for x in manifest]
fits=FITTED_PRESETS
fields=['E','cap','ep','res','soft','n','seat']
original=dict(E=5.,cap=500.,ep=15.,res=60.,soft=8.,n=1.,seat=0.)
with st.sidebar:
    st.header('Black simulation curve')
    preset=st.selectbox('Soil parameter preset',labels+['Original illustrative model'],key='preset')
    idx=labels.index(preset) if preset in labels else 5
    reset=st.button('Reload soil preset')
    st.caption('Presets change the soil curve. Geometry, lateral expansion and wrap settings remain editable.')
    with st.expander('Water content by test (%)'):
        st.write('Water mass as a percentage of dry soil mass. Leave unknown values blank.')
        water=[st.number_input(name,min_value=0.,value=0. if i==3 else None,key=f'water{i}') for i,name in enumerate(labels)]
        target=st.number_input('Target water content (%)',min_value=0.,value=None,key='target')
        st.caption('Interpolate between displacement-controlled tests only. T5 uses load control. This assumes comparable specimens; the curves alone cannot isolate moisture effects.')
        anchors=sorted((w,i) for i,w in enumerate(water[:4]) if w is not None)
        valid=len(anchors)>=2 and len(set(w for w,i in anchors))==len(anchors) and target is not None and anchors[0][0]<=target<=anchors[-1][0]
        if not valid:st.caption('Enter at least two distinct readings without duplicates and a target within their range.')
        interpolate=st.button('Apply water interpolation',disabled=not valid,key='apply_water')
    if reset or st.session_state.get('loaded')!=preset or interpolate:
        row=(fits+[original])[idx]
        st.session_state.loaded=preset
        st.session_state.source=preset
        if interpolate:
            row={k:float(np.interp(target,[w for w,i in anchors],[fits[i][k] for w,i in anchors])) for k in fields}
            st.session_state.source=f'Interpolated at {target:g}% using '+', '.join(f'T{i+1}: {w:g}%' for w,i in anchors)
        for k in fields:st.session_state['bag_'+k]=row[k]

    def box(label,value,key,minimum=0.,help=None):
        result=st.number_input(label,min_value=float(minimum),value=None if value is None else float(value),format='%.6g',key='bag_'+key,help=help)
        if result is None:st.error('Enter '+label);st.stop()
        return result
    st.header('Rectangular specimen')
    st.caption('Nominal bag size: 254 mm per side. Test dimensions are independently editable.')
    H=box('Initial height (mm)',254,'H',.001)/1000
    W=box('Initial width (mm)',254,'W',.001)/1000
    D=box('Initial depth (mm)',254,'D',.001)/1000
    st.header('Soil response')
    n=box('Loading exponent n',None,'n',1.,help='Controls how quickly soil resistance builds after the offset. A larger n gives less resistance early and a steeper rise near the peak.')
    st.caption('Controls how quickly soil resistance builds after the offset. A larger n gives less resistance early and a steeper rise near the peak.')
    seat=box('Soil mobilization offset (mm)',None,'seat',help='Shortening before the soil starts resisting. At 5 mm, only the wrap contributes during the first 5 mm.')
    st.caption('Shortening before the soil starts resisting. At 5 mm, only the wrap contributes during the first 5 mm.')
    E=box('Soil stiffness scale Eₛ (MPa)',None,'E',.001,help='Raise this to increase soil resistance at a given compression before the peak. It equals the initial tangent modulus only when n = 1 and the offset is zero.')*1e6
    st.caption('Raise this to increase soil resistance at a given compression before the peak. It equals the initial tangent modulus only when n = 1 and the offset is zero.')
    cap=box('Soil loading-curve stress scale q꜀ (kPa)',None,'cap',.001,help='Controls how much the loading curve flattens. A higher value allows a higher peak stress. The peak itself is calculated.')*1000
    st.caption('Controls how much the loading curve flattens. A higher value allows a higher peak stress. The peak itself is calculated.')
    ep=box('Strain at soil peak (%)',None,'ep',.001,help='Shortening at the soil peak as a percentage of initial height. At 254 mm, 15% means 38.1 mm.')/100
    st.caption('Shortening at the soil peak as a percentage of initial height. At 254 mm, 15% means 38.1 mm.')
    res=box('Residual soil resistance (% of peak)',None,'res',help='Fraction of peak soil stress retained after substantial compression. At 60%, a 300 kPa peak approaches 180 kPa.')/100
    st.caption('Fraction of peak soil stress retained after substantial compression. At 60%, a 300 kPa peak approaches 180 kPa.')
    soft=box('Soil softening strain scale (%)',None,'soft',.001,help='Extra strain needed to complete 63% of the drop toward residual stress. A smaller value makes the decline sharper.')/100
    st.caption('Extra strain needed to complete 63% of the drop toward residual stress. A smaller value makes the decline sharper.')
    lat=box('Effective lateral expansion ratio β',.3,'lat',help='Sideways expansion divided by axial compression. At β = 0.30, 10% compression gives 3% expansion and stretches the wrap.')
    st.caption('Sideways expansion divided by axial compression. At β = 0.30, 10% compression gives 3% expansion and stretches the wrap.')
    st.header('Bag material')
    material=st.selectbox('Bag material',['Paper','Membrane'],key='bag_material')
    st.caption('Selection loads illustrative editable presets. These are not measured bag properties.')
    defaults=(300,.2,15,1.5,0) if material=='Paper' else (5,.5,10,5,10)
    be=box('Bag Young’s modulus (MPa)',defaults[0],material+'E')*1e6
    bt=box('Bag thickness (mm)',defaults[1],material+'t')/1000
    rupture=st.checkbox('Include bag rupture / damage',True,key='bag_rupture')
    strength=box('Bag tensile strength (MPa)',defaults[2],material+'strength')*1e6
    bs=box('Bag softening strain scale (%)',defaults[3],material+'soft',.001)/100
    br=box('Residual bag resistance (%)',defaults[4],material+'res')/100
    conf=box('Axial confinement multiplier',3,'conf')
    st.header('Tape reinforcement')
    st.caption('Reported wrap: Gorilla duct tape, 2 in × 30 yd roll. Set rings to zero for an unwrapped specimen.')
    rings=st.number_input('Single tape rings',min_value=0,value=4 if material=='Paper' else 0,key='rings_'+material)
    band=box('Ring width (mm)',50.8,'band',.001)/1000
    stiffness=box('Tape tensile stiffness per unit width (kN/m)',0,'tape_K',help='Divide strip tension in kN by strip width in metres and by tensile strain as a fraction.')*1000
    ratio=rings*band/H
    st.caption(f'Total band width: {rings*band*1000:g} mm · {ratio:.1%} of initial height.')
    if ratio>1:st.warning('Bands exceed the height. The model counts overlapping layers additively.')
    st.header('Simulation range')
    maxe=box('Maximum axial strain (%)',31,'maxe',.001)/100
    points=int(box('Number of simulation points',601,'points',50))
p=BagParameters(
    height=H, width=W, depth=D, soil_E=E, soil_cap=cap, peak_strain=ep,
    residual_ratio=res, soil_softening=soft, lateral_ratio=lat, bag_E=be,
    bag_thickness=bt, bag_strength=strength, rupture_softening=bs,
    bag_residual=br, confinement_factor=conf, rupture=rupture,
    tape_rings=rings, tape_width=band, tape_stiffness=stiffness,
    exponent=n, seating=seat/(1000*H),
)
if rings and not stiffness:st.warning("Tape stiffness is unknown. The simulation excludes tape resistance until you enter a stiffness in the sidebar.")
try:
    if points>20000:raise ValueError('Use at most 20,000 simulation points.')
    sim=response(p,np.unique(np.r_[np.linspace(0,maxe,points),min(maxe,ep)]))
except ValueError as exc:st.error(str(exc));st.stop()
st.markdown('**Black curve · starting values:** '+st.session_state.source)
st.caption('Fits use nominal 254 mm cubes, default paper and zero explicit tape stiffness. The effective soil curve absorbs unmodeled effects including tape. Adding tape can double count resistance. Compare within recorded travel.')
with st.expander('Compare all five calibrations · fixed reference settings'):
    st.dataframe([{'Test':labels[j],'Water (%)':water[j],'Peak (mm)':r['travel_mm'],'Original RMSE (kN)':r['before'],'Fitted RMSE (kN)':r['after'],**{k:r[k] for k in fields}} for j,r in enumerate(fits)],hide_index=True)
    st.caption('In-sample errors use 200 equal travel bins per record. Peak strain equals peak travel divided by 254 mm. Least squares gives the peak extra weight. Sudden drops and reloading are smoothed. Short post-peak records poorly constrain residuals, including fits at zero. These are descriptive fits, not independent validation.')
selected=st.multiselect('Tests to display',labels,default=[preset] if preset in labels else labels,key=f'selected{idx}')
confirmed=st.checkbox('I have entered the actual test dimensions for stress–strain comparison',False)
st.caption('Test displacement starts as position change relative to the first reading. Adjust contact offsets and known machine compliance below.')
tests=[];config=[]
with st.expander('Test dimensions and measurement corrections'):
    st.markdown('Corrected shortening = position change − contact offset − machine compliance × corrected force. Positive contact offset removes seating travel. Negative corrected values remain in downloads and are omitted from comparisons. No automatic fitting or seating correction is applied. Per-test fields retain edits when sidebar dimensions change.')
    for item in manifest:
        i=item['id'];st.markdown('**'+item['label']+'** — '+item['source'])
        cols=st.columns(3)
        th=cols[0].number_input('Height (mm)',min_value=.001,value=254.,key=f'th{i}')
        tw=cols[1].number_input('Width (mm)',min_value=.001,value=254.,key=f'tw{i}')
        td=cols[2].number_input('Depth (mm)',min_value=.001,value=254.,key=f'td{i}')
        cols=st.columns(3)
        offset=cols[0].number_input('Contact offset (mm)',value=0.,key=f'offset{i}')
        tare=cols[1].number_input('Load tare (N)',value=0.,key=f'tare{i}')
        compliance=cols[2].number_input('Machine compliance (mm/kN)',min_value=0.,value=0.,key=f'compliance{i}')
        a=np.loadtxt(ROOT/'data'/f'test_{i}.csv',delimiter=',',skiprows=1)
        x,f=corrected_test(a[:,0],a[:,1],offset,tare,compliance)
        tests.append(dict(item=item,x=x,f=f,strain=x/th,stress=f/(tw*td)*1000))
        config.append(dict(test=i,water_percent=water[i-1],label=item["label"],height_mm=th,width_mm=tw,depth_mm=td,contact_offset_mm=offset,tare_N=tare,compliance_mm_kN=compliance))
loadtab,stresstab,components,theory=st.tabs(['Load–displacement','Stress–strain','Component response','Model explanation'])
colors=['#2563eb','#16a34a','#9333ea','#ea580c','#0891b2']
def figure(stress=False):
    fig=go.Figure(go.Scatter(x=sim['strain']*100 if stress else sim['shortening_m']*1000,y=sim['stress_Pa']/1000 if stress else sim['force_N']/1000,name='Simulation',line=dict(color='#000000',width=3)))
    for j,t in enumerate(tests):
        if t['item']['label'] not in selected:continue
        ix=np.flatnonzero((t['x']>=0)&(t['f']>=0));ix=ix[::max(1,len(ix)//2500)]
        fig.add_trace(go.Scatter(x=t['strain'][ix]*100 if stress else t['x'][ix],y=t['stress'][ix] if stress else t['f'][ix]/1000,name=t['item']['label'],line=dict(color=colors[j]),mode='lines'))
    fig.data=fig.data[1:]+fig.data[:1]
    fig.update_layout(height=630,xaxis_title='Axial engineering strain (%)' if stress else 'Shortening / corrected position change (mm)',yaxis_title='Nominal axial stress (kPa)' if stress else 'Load (kN)',legend=dict(orientation='h',font_size=15,y=-.2),margin=dict(b=175),font_size=16)
    return fig
with loadtab:
    st.plotly_chart(figure(),width='stretch')
    st.caption('The simulated load uses sidebar dimensions. Test loads use their own corrections. Geometry must match for a meaningful load comparison. Display traces are downsampled; metrics and downloads use full data.')
    metrics=[]
    for t in tests:
        if t['item']['label'] not in selected:continue
        ok=(t['x']>=0)&(t['f']>=0)&(t['x']<=sim['shortening_m'][-1]*1000)
        bins=np.linspace(0,sim['shortening_m'][-1]*1000,101);ids=np.digitize(t['x'],bins)
        pairs=[(float(np.mean(t['x'][ok&(ids==b)])),float(np.mean(t['f'][ok&(ids==b)]))) for b in range(1,101) if np.any(ok&(ids==b))]
        rmse=None
        if pairs:
            xx,yy=np.array(pairs).T;pred=np.interp(xx,sim['shortening_m']*1000,sim['force_N']);rmse=float(np.sqrt(np.mean((pred-yy)**2))/1000)
        peak=int(np.argmax(t['f']))
        metrics.append({'Test':t['item']['label'],'Recorded peak (kN)':float(t['f'][peak]/1000),'Corrected travel at peak (mm)':float(t['x'][peak]),'Overlap RMSE (kN)':rmse,'Occupied displacement bins':len(pairs)})
    st.dataframe(metrics,hide_index=True)
    st.caption('RMSE compares means in occupied displacement bins over the common range with equal bin weights. It describes agreement, not independent validation. Peaks can lie outside the simulation range. No parameters are fitted automatically.')
with stresstab:
    if confirmed:st.plotly_chart(figure(True),width='stretch')
    else:st.info('Enter actual test dimensions above and confirm them to display stress–strain comparisons.')
with components:
    fig=go.Figure()
    for key,name in [('soil_stress_Pa','Soil contribution'),('bag_contribution_Pa','Bag confinement contribution'),('tape_contribution_Pa','Tape confinement contribution'),('stress_Pa','Total')]:fig.add_trace(go.Scatter(x=sim['strain']*100,y=sim[key]/1000,name=name))
    fig.update_layout(xaxis_title='Axial strain (%)',yaxis_title='Nominal axial stress (kPa)',height=420);st.plotly_chart(fig,width='stretch')
    st.caption('The bag contribution is additional axial resistance induced by lateral confinement. Direct axial load in bag fabric is omitted.')
with theory:
    render_soil_parameters(p)
    st.subheader('2. Bag tension and optional damage')
    st.markdown('Prescribe lateral strain εₗ = βε. β is an effective expansion ratio. The intact bag develops tensile stress Eᵦεₗ, where Eᵦ is bag Young’s modulus. With damage enabled, tensile strength fᵦ is reached at εᵣ = fᵦ/(Eᵦβ). Resistance then decays toward residual fraction Rᵦ over strain scale sᵦ. Paper and membrane use editable illustrative presets.')
    st.latex(r'\sigma_b(\varepsilon>\varepsilon_r)=f_b[R_b+(1-R_b)e^{-(\varepsilon-\varepsilon_r)/s_b}]')
    st.subheader('3. Approximate confinement and total force')
    st.markdown('For initial width W and depth D, use equivalent radius rₑ = 2A/P = WD/(W+D), with area A = WD and perimeter P = 2(W+D). Bag thickness tᵦ converts tensile stress to an equivalent lateral pressure pᵦ. An empirical multiplier c converts this into extra axial resistance.')
    st.markdown('The tape stretches as the bag widens. Each ring adds tension around the perimeter. To estimate its average effect, multiply the number of rings **n** by their width **b** and divide by the initial height **H**. Four 50.8 mm rings on a 254 mm bag give a factor of 0.80.')
    st.latex(r'p_b=t_b\sigma_b/r_e,\qquad p_t=\frac{nb}{H}\frac{K_t\beta\varepsilon}{r_e}')
    st.markdown('Tape tensile stiffness per unit width **Kₜ** is the slope of tension per width versus tensile strain. The model assumes the tape follows the lateral strain and stays intact even after paper damage. It averages pressure over the height and omits slip, peeling and tape rupture.')
    st.latex(r'F=WD[q_s+c(p_b+p_t)],\qquad\delta=H\varepsilon')
    st.markdown('This is a phenomenological monotonic loading envelope. The equivalent-radius rule is an approximation for rectangular bags, not an exact membrane solution. Lateral expansion is prescribed rather than solved by radial equilibrium. Corners, seams, paper anisotropy, end friction, local bulging, and confinement feedback on dilation are omitted. Initial dimensions define nominal stresses. Unloading, cyclic plasticity, gas pressure, and time-dependent behavior are not modeled.')
    st.subheader('4. Interpreting comparisons')
    st.markdown('The source columns are Position (in) and Load (lbf). Conversion factors are 25.4 mm/in and 4.4482216152605 N/lbf. The first position is a provisional travel origin. Contact offsets and compliance require test information. Load drops alone do not identify whether soil or bag failed. Different parameter combinations can fit similar axial curves. Tests 1–3 are the standard displacement-controlled series. Compare Test 4 (dried sand) and Test 5 (load control) separately. The curve uses prescribed shortening; it does not simulate the machine controller or infer moisture from load. Water interpolation changes fitted parameters only when applied. Use measured metadata and held-out tests before claiming validation.')
    st.markdown('[Measurement reference: Instron, Universal Testing Machine Compliance](https://www.instron.com/wp-content/uploads/2024/07/compliance-correction.pdf). The response equations above are empirical model choices.')
def csv_text(columns):
    f=io.StringIO();w=csv.writer(f);w.writerow(columns);w.writerows(zip(*columns.values()));return f.getvalue()
st.download_button('Download simulated response CSV',csv_text(sim),'bag_simulation.csv','text/csv')
st.download_button('Download model and comparison settings',json.dumps(dict(starting_values=st.session_state.source,target_water_percent=target,material=material,parameters_SI=asdict(p),maximum_strain=maxe,points=points,test_settings=config),indent=2),'bag_settings.json','application/json')
with st.expander('Source data and corrected-data downloads'):
    st.caption('Five supplied records are bundled as full-resolution numeric CSV conversions in data/. Publishing this project makes these records accessible to app viewers.')
    for t in tests:st.download_button(t['item']['label']+' corrected CSV',csv_text(dict(corrected_shortening_mm=t['x'],corrected_force_N=t['f'],engineering_strain=t['strain'],nominal_stress_kPa=t['stress'])),f"test_{t['item']['id']}_{t['item']['condition'].lower().replace(' ','_')}_cube_{t['item']['cube']}_{t['item']['control'].lower()}_control_corrected.csv" ,'text/csv',key=f"export{t['item']['id']}")
