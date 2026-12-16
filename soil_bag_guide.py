"""Interactive explanations of empirical soil-bag model parameters."""
import numpy as np
from bag_model import loading_strain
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
| Eₛ — soil stiffness scale | Slope with respect to mobilized strain at its origin | {p.soil_E/1e6:.3g} MPa |
| q꜀ — loading-curve stress scale | Asymptote of the loading branch if it were continued without softening | {p.soil_cap/1000:.3g} kPa |
| εₚ — strain at soil peak | Compression strain where the soil curve switches to softening | {p.peak_strain*100:.3g}% |
| qₚ — calculated soil peak stress | Loading stress evaluated at εₚ | {qp/1000:.3g} kPa |
| Rₛ — residual soil fraction | Fraction of peak stress approached after softening | {p.residual_ratio*100:.3g}% |
| sₛ — softening strain scale | Additional strain over which 63.2% of the peak-to-residual drop occurs | {p.soil_softening*100:.3g} percentage points |''')
    if p.residual_ratio==1:
        st.caption('With residual fraction equal to 100%, the soil curve stays at its peak after εₚ, so there is no softening drop.')
    if es>limit:
        st.caption('The point εₚ + sₛ falls beyond the illustrated strain range and is not marked.')
    st.markdown('**Loading branch.** A loose specimen may shorten before much resistance develops. The effective offset d delays the soil response while the bag still stretches. A larger exponent n delays the rise further. These fitted values describe the curve; they cannot distinguish compaction from machine seating.')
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
