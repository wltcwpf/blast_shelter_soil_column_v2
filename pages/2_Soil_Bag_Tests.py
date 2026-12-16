from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
import csv,io,json
from dataclasses import asdict
import numpy as np
import plotly.graph_objects as go
import streamlit as st
from bag_model import BagParameters,response,corrected_test
from soil_bag_guide import render_soil_parameters
st.set_page_config(page_title='Soil–bag compression tests',layout='wide')
st.title('Soil–bag compression and test comparison')
st.markdown('Compress a rectangular soil specimen inside a bag and compare its predicted response with the five supplied tests. Soil compression mobilizes bag tension and confinement. Soil softening and optional bag rupture allow the total resistance to decline.')
st.info('Test setup: KEVIDKO Solex natural kraft paper bag with rope handles, nominally 10 × 10 × 10 in (254 mm per side). Four single rings of 2 in Gorilla duct tape sit side by side around the bag, covering 8 of 10 inches of its height.')
st.caption('Black or silver tape was used; color by test was not recorded here. The listed 100 gsm paper was a different supplier’s option. Soil and paper properties are illustrative. Use measured filled dimensions when available.')
manifest=json.loads((ROOT/'data/manifest.json').read_text());labels=[x['label'] for x in manifest]
fits=json.loads((ROOT/'data/fits.json').read_text())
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
    n=box('Loading exponent n',None,'n',1.)
    seat=box('Soil mobilization offset (mm)',None,'seat')
    E=box('Soil stiffness scale Eₛ (MPa)',None,'E',.001)*1e6
    cap=box('Soil loading-curve stress scale q꜀ (kPa)',None,'cap',.001)*1000
    ep=box('Strain at soil peak (%)',None,'ep',.001)/100
    res=box('Residual soil resistance (% of peak)',None,'res')/100
    soft=box('Soil softening strain scale (%)',None,'soft',.001)/100
    lat=box('Effective lateral expansion ratio β',.3,'lat',help='Prescribed effective expansion ratio, not a full 3D Poisson law.')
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
p=BagParameters(H,W,D,E,cap,ep,res,soft,lat,be,bt,strength,bs,br,conf,rupture,tape_rings=rings,tape_width=band,tape_stiffness=stiffness,exponent=n,seating=seat/(1000*H))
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
