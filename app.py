import io, math, base64, json, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import engine, storage

st.set_page_config(page_title='V60 | Golden Window',page_icon='☕',layout='wide')
ROOT=Path(__file__).parent
st.markdown('''<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Fraunces:opsz,wght@9..144,500;9..144,650&display=swap');
:root{--dark:#30241f;--cream:#faf6f0;--brown:#916441;--line:#e7ddd1}
.stApp{background:#faf6f0;color:#30241f;font-family:'DM Sans',sans-serif}
section[data-testid="stSidebar"]{background:#f0e8dc;border-right:1px solid #e4d9cb}
.block-container{max-width:1160px;padding-top:1.4rem;padding-bottom:3rem}
h1,h2,h3{font-family:'Fraunces',Georgia,serif;color:#30241f;letter-spacing:-.025em}
h1{font-size:2.55rem}h2{font-size:1.7rem}h3{font-size:1.3rem}
[data-testid="stMetric"]{background:white;border:1px solid var(--line);border-radius:16px;padding:17px}
.stButton>button[kind="primary"]{background:#68432f;border-radius:12px;border:0;transition:transform .18s,box-shadow .18s}
.stButton>button[kind="primary"]:hover{background:#80553a;transform:translateY(-2px);box-shadow:0 6px 18px #49301d25}
.stButton>button{border-radius:12px;transition:transform .18s}
.stButton>button:hover{transform:translateY(-1px)}
[data-testid="stTabs"] button{font-weight:600}
[data-testid="stNumberInput"] input{background:#fffaf3!important}
[data-testid="stDataFrame"], [data-testid="stDataEditor"]{border-radius:12px;overflow:hidden}
.stApp::before{content:'';position:fixed;inset:0;pointer-events:none;z-index:0;background:radial-gradient(ellipse at 92% 9%,rgba(186,142,100,.13),transparent 35%)}
[data-testid="stSidebar"]{background:linear-gradient(180deg,#f0e7d9,#faf6ef)!important}
.hero{border-radius:22px;padding:36px 38px;background:linear-gradient(95deg,rgba(29,20,15,.92),rgba(43,27,18,.58)),url('https://images.unsplash.com/photo-1495474472287-4d71bcdd2085?auto=format&fit=crop&w=1600&q=80') center 47%/cover;color:#fff;min-height:190px;margin-bottom:22px;animation:fadeUp .55s ease both}
.hero h1{color:#fff;margin:0 0 8px;font-size:2.4rem}.hero p{color:#eee2d7;max-width:620px;margin:0}
.eyebrow{font-size:.72rem;letter-spacing:.2em;text-transform:uppercase;color:#c8a17d;font-weight:700;margin-bottom:10px}
.panel{background:white;border:1px solid #e8ded1;border-radius:18px;padding:19px;margin:9px 0 15px}
.note{color:#786d62;font-size:.88rem}
@keyframes fadeUp{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:translateY(0)}}
@media(prefers-reduced-motion:reduce){*,*:before,*:after{animation:none!important;transition:none!important}}
</style>''',unsafe_allow_html=True)

def hero(kicker,title,description):
    st.markdown(f'<div class="hero"><div class="eyebrow">{kicker}</div><h1>{title}</h1><p>{description}</p></div>',unsafe_allow_html=True)

def mins(x):
    if x is None or not np.isfinite(x): return 'Tidak tercapai'
    sec=int(round(float(x)*60));return f'{sec//60} menit {sec%60:02d} detik'

def graph(t0,amb,k,lo,hi,w,compare=False,step=.5):
    end=max(18.,min(65.,(w.get('end') or 15.)+6))
    ts=np.linspace(0,end,350)
    fig=go.Figure()
    fig.add_trace(go.Scatter(x=ts,y=engine.cooling(ts,t0,amb,k),name='Model analitik',line=dict(color='#7b4e32',width=3)))
    if compare:
        num=engine.integrate(t0,amb,k,step,end)
        fig.add_trace(go.Scatter(x=np.r_[0,num.t_end],y=np.r_[t0,num.euler_after],name='Euler',line=dict(color='#3c86a4',dash='dash',width=2)))
        fig.add_trace(go.Scatter(x=np.r_[0,num.t_end],y=np.r_[t0,num.rk4_after],name='RK4',line=dict(color='#4e8b68',dash='dot',width=2)))
    fig.add_hrect(y0=lo,y1=hi,fillcolor='#c1a275',opacity=.16,line_width=0,annotation_text='Rentang suhu pilihan',annotation_position='top left')
    for val,label in [(w.get('start'),'Mulai'),(w.get('end'),'Akhir')]:
        if val is not None: fig.add_vline(x=val,line_color='#b07b50',line_dash='dot',annotation_text=label,annotation_position='top')
    fig.update_layout(template='plotly_white',height=390,margin=dict(l=15,r=15,t=35,b=15),paper_bgcolor='rgba(0,0,0,0)',plot_bgcolor='white',xaxis_title='Waktu sejak dituang (menit)',yaxis_title='Suhu kopi (°C)',legend=dict(orientation='h',y=1.14),hovermode='x unified')
    return fig

def load_trial(name):
    md,rows=storage.get_trial(name)
    return md,engine.validate_observations(pd.DataFrame(rows))

def trial_stats():
    result=[]
    for name in storage.list_trials():
        try:
            md,df=load_trial(name); fit=engine.fit_k(df,float(md['ambient']))
            result.append(dict(dataset=name,volume_ml=float(md['volume_ml']),k=fit['k'],rmse=fit['rmse'],coffee_g=float(md.get('coffee_g',15)),ratio=float(md.get('ratio',15)),simulated=bool(md.get('simulated',False)),n=len(df)))
        except Exception: pass
    return result

def get_parameter(volume):
    model=storage.get_active()
    if model and model['min_v']<=volume<=model['max_v']:
        return engine.k_at_volume(model,volume),'Kalibrasi eksploratif',model
    return 0.05*(200/volume)**.35,'Simulasi umum (asumsi)',None

def csv_read(upload):
    raw=upload.getvalue()
    if upload.name.lower().endswith(('.xlsx','.xls')): d=pd.read_excel(io.BytesIO(raw))
    else:
        try:d=pd.read_csv(io.BytesIO(raw),encoding='utf-8-sig',sep=None,engine='python')
        except Exception:d=pd.read_csv(io.BytesIO(raw),encoding='utf-8-sig')
    d.columns=[str(c).strip().lower().replace('\ufeff','') for c in d.columns]
    aliases={'waktu (menit)':'time_min','waktu':'time_min','time':'time_min','suhu kopi (°c)':'temp_c','suhu kopi':'temp_c','temperature':'temp_c','suhu':'temp_c'}
    d=d.rename(columns=aliases)
    return engine.validate_observations(d)

if 'calc' not in st.session_state:st.session_state.calc=None
if 'lab_source' not in st.session_state:st.session_state.lab_source='Buat dataset baru'
if 'lab_choice' not in st.session_state:st.session_state.lab_choice=None

with st.sidebar:
    st.markdown('## ☕ V60')
    st.caption('GOLDEN WINDOW · COFFEE SCIENCE')
    page=st.radio('Navigasi',['01 · Kalkulator kopi','02 · Laboratorium','03 · Numerical methods'],label_visibility='collapsed')
    st.divider()
    active=storage.get_active()
    if active:
        st.success('Kalibrasi aktif')
        st.caption(f"{len(active.get('trials',[]))} dataset · {active['min_v']:.0f}–{active['max_v']:.0f} mL")
        st.caption('Sumber: '+', '.join(active.get('trials',[])))
        st.caption('Kalibrasi awal; validasi empiris belum otomatis terpenuhi.')
    else:st.info('Simulasi umum tersedia tanpa dataset.')
    st.caption('Metode Numerik · Kelompok 3')

if page.startswith('01'):
    hero('V60 · Brew & enjoy','Kapan kopimu siap dinikmati?','Masukkan resep yang biasa kamu seduh. Lihat perkiraan waktu konsumsi tanpa perlu memahami persamaan.')
    st.subheader('Buat resep')
    a,b,c=st.columns(3)
    with a: coffee=st.number_input('Bubuk kopi (g)',min_value=3.,max_value=80.,value=15.,step=1.)
    with b: ratio=st.number_input('Rasio air per gram kopi (1 : …)',min_value=8.,max_value=25.,value=15.,step=.5)
    with c: brew=st.number_input('Suhu air seduh (°C)',min_value=60.,max_value=100.,value=93.,step=1.)
    a,b,c=st.columns(3)
    with a: amb=st.number_input('Suhu ruangan (°C)',min_value=10.,max_value=40.,value=27.,step=1.)
    with b: lo=st.number_input('Batas suhu minum bawah (°C)',min_value=30.,max_value=85.,value=58.,step=1.)
    with c: hi=st.number_input('Batas suhu minum atas (°C)',min_value=35.,max_value=90.,value=66.,step=1.)
    with st.expander('Pengaturan tambahan · jika kamu punya hasil pengukuran'):
        measured=st.checkbox('Saya mengukur suhu kopi tepat setelah dituang',value=False)
        t0=st.number_input('Suhu awal kopi terukur (°C)',min_value=30.,max_value=100.,value=80.,step=.5,disabled=not measured)
        actual=st.checkbox('Saya mengukur volume kopi di mug',value=False)
        measured_v=st.number_input('Volume terukur (mL)',min_value=20.,max_value=1200.,value=195.,step=5.,disabled=not actual)
        retention=st.number_input('Asumsi retensi air (g/g)',min_value=.5,max_value=4.,value=2.,step=.1)
    v_est,water=engine.estimate_volume(coffee,ratio,retention)
    volume=measured_v if actual else v_est
    st.info(f'☕ **Resep otomatis:** {coffee:g} g × 1:{ratio:g} = **{water:.0f} g air seduh** → **{volume:.0f} mL kopi** ({"volume terukur" if actual else "perkiraan setelah retensi air"}).')
    if st.button('Hitung waktu minum',type='primary',use_container_width=True):
        if lo>=hi:st.error('Batas bawah harus lebih rendah daripada batas atas.')
        elif volume<=0:st.error('Volume estimasi harus positif.')
        else:
            k,source,model=get_parameter(volume)
            # No empirically validated transfer from brew temperature to cup temperature.
            initial=t0 if measured else 80.+(brew-93.)*.25
            initial_source='Pengukuran pengguna' if measured else 'Asumsi demonstrasi: 80°C + 0,25 × (suhu seduh − 93°C); bukan hubungan empiris tervalidasi'
            try:
                w=engine.window(initial,amb,k,lo,hi)
                st.session_state.calc=dict(coffee=coffee,ratio=ratio,brew=brew,ambient=amb,lo=lo,hi=hi,volume=volume,water=water,k=k,t0=initial,source=source,initial_source=initial_source,w=w,model=model)
            except Exception as ex:st.error(str(ex))
    calc=st.session_state.calc
    if calc:
        st.divider();st.subheader('Hasil seduhanmu')
        st.caption(f"Resep terakhir dihitung: {calc['coffee']:g} g · 1:{calc['ratio']:g} · {calc['volume']:.0f} mL. Ubah input lalu klik Hitung untuk memperbarui.")
        st.info(f"**{calc['source']}** · {calc['initial_source']}")
        w=calc['w']
        if w['state']=='below':st.warning('Kopi sudah lebih dingin dari rentang pilihan pada waktu awal.')
        else:
            x,y,z=st.columns(3)
            x.metric('Mulai rentang',mins(w.get('start')))
            y.metric('Akhir rentang',mins(w.get('end')))
            z.metric('Durasi jendela',mins(w.get('duration')))
        st.plotly_chart(graph(calc['t0'],calc['ambient'],calc['k'],calc['lo'],calc['hi'],w),use_container_width=True)
        st.caption('Waktu dihitung sejak kopi selesai dituang ke mug. Jendela suhu bukan batas wajib menghabiskan kopi.')
        st.markdown(f"**Ringkasan:** Pada suhu awal {calc['t0']:.1f}°C dan suhu ruang {calc['ambient']:.1f}°C, resep {calc['coffee']:g} g (1:{calc['ratio']:g}) diperkirakan mulai berada dalam rentang {calc['lo']:g}–{calc['hi']:g}°C setelah **{mins(w.get('start'))}**. Hasil dihitung dengan konstanta k = {calc['k']:.5f} menit⁻¹ dari **{calc['source']}**.")
        if calc.get('model'):
            st.caption('Dataset sumber k(V): '+', '.join(calc['model'].get('trials',[])))

        if st.button('Lihat pembuktian numerik untuk resep ini →',use_container_width=True):
            st.info('Pilih **03 · Numerical methods** pada menu kiri. Parameter terakhir akan digunakan otomatis.')

elif page.startswith('02'):
    hero('The brew lab','Data mudah dikelola.','Simpan, perbarui, hapus, dan kalibrasi data dalam satu halaman. Tidak perlu mengatur file database secara manual.')
    tab1,tab2=st.tabs(['Dataset & editor','Kalibrasi model'])
    with tab1:
        names=storage.list_trials()
        st.subheader('Kelola dataset')
        st.caption('Buat baru, unggah CSV, atau buka dataset lama. Resep dihitung langsung; simpan hanya setelah memeriksa data.')
        a,b=st.columns([2,1])
        with a:
            mode=st.radio('Sumber data',['Buat dataset baru','Edit dataset tersimpan','Upload CSV / Excel'],horizontal=True,key='lab_source')
        chosen=None
        if mode=='Edit dataset tersimpan':
            if names: chosen=st.selectbox('Dataset yang diedit',names,key='lab_edit_select')
            else:st.info('Belum ada dataset tersimpan. Buat dataset baru atau impor dari cadangan.')
        upload=None
        if mode=='Upload CSV / Excel':upload=st.file_uploader('Pilih file CSV/Excel',type=['csv','xlsx','xls'],key='lab_upload')
        md={}; df=pd.DataFrame({'time_min':np.arange(0,10.5,.5),'temp_c':[None]*21})
        if chosen:md,df=load_trial(chosen)
        elif upload:
            try:df=csv_read(upload);st.success(f'{len(df)} baris suhu terbaca. Isi resep lalu simpan.')
            except Exception as ex:st.error(f'File tidak terbaca: {ex}')
        st.markdown('#### Resep dan identitas')
        a,b,c=st.columns(3)
        with a:key=st.text_input('Kode dataset',value=chosen or '',placeholder='V60-15G-R15',key=f'code_{chosen or mode}')
        with b:coffee=st.number_input('Bubuk kopi (g)',min_value=1.,max_value=100.,value=float(md.get('coffee_g',15.)),step=1.,key=f'coffee_{chosen or mode}')
        with c:ratio=st.number_input('Rasio air : kopi (1 : …)',min_value=5.,max_value=30.,value=float(md.get('ratio',15.)),step=.5,key=f'ratio_{chosen or mode}')
        retention=st.number_input('Asumsi retensi air (g/g)',min_value=.5,max_value=4.,value=float(md.get('retention',2.)),step=.1,key=f'retention_{chosen or mode}')
        est,water=engine.estimate_volume(coffee,ratio,retention)
        st.info(f'**Dihitung otomatis:** air seduh = {coffee:g} × {ratio:g} = **{water:.1f} g** · kopi jadi ≈ **{est:.1f} mL** (asumsi retensi {retention:g} g/g).')
        actual=st.checkbox('Saya memiliki pengukuran volume kopi jadi (bukan estimasi)',value=bool(md.get('volume_measured',False)),key=f'measured_{chosen or mode}')
        if actual:
            volume=st.number_input('Volume kopi terukur (mL)',min_value=20.,max_value=1500.,value=float(md.get('volume_ml',est)),step=1.,key=f'actual_volume_{chosen or mode}')
            st.caption('Volume terukur dipakai dalam regresi k(V), meskipun berbeda dari estimasi resep.')
        else:
            volume=est
            st.caption('Volume untuk analisis mengikuti resep secara otomatis. Ini perkiraan, bukan hasil ukur.')
        a,b,c=st.columns(3)
        with a:ambient=st.number_input('Suhu ruangan (°C)',min_value=5.,max_value=45.,value=float(md.get('ambient',27.)),step=.5,key=f'ambient_{chosen or mode}')
        with b:brew=st.number_input('Suhu air seduh (°C)',min_value=40.,max_value=100.,value=float(md.get('brew',93.)),step=1.,key=f'brew_{chosen or mode}')
        with c:simulated=st.checkbox('Dataset simulasi / dummy',value=bool(md.get('simulated',True)),key=f'sim_{chosen or mode}')
        st.markdown('#### Data waktu dan suhu')
        st.caption('Suhu pada t = 0 adalah suhu kopi setelah selesai dituang, bukan suhu air seduh. Edit sel langsung atau unggah CSV.')
        edited=st.data_editor(df[['time_min','temp_c']],num_rows='dynamic',hide_index=True,use_container_width=True,key=f'editor_{chosen or mode}_{getattr(upload,"name","")}')
        if st.button('Simpan dataset & perbarui analisis',type='primary',use_container_width=True):
            try:
                if not key.strip():raise ValueError('Isi kode dataset terlebih dahulu.')
                cleaned=engine.validate_observations(edited)
                if volume<=0:raise ValueError('Volume harus positif.')
                if chosen and key.strip()!=chosen and key.strip() in names:raise ValueError('Kode baru sudah digunakan dataset lain.')
                metadata=dict(coffee_g=coffee,ratio=ratio,retention=retention,volume_ml=volume,ambient=ambient,brew=brew,volume_measured=actual,simulated=simulated)
                storage.save_trial(key.strip(),metadata,cleaned.to_dict('records'))
                if chosen and chosen!=key.strip():storage.delete_trial(chosen)
                st.success(f'Dataset {key.strip()} disimpan: {len(cleaned)} pengukuran · {volume:.1f} mL. Kalibrasi lama yang memakai dataset ini dinonaktifkan jika data berubah.');st.rerun()
            except Exception as ex:st.error(str(ex))
        if chosen:
            st.divider()
            with st.expander('Hapus dataset yang sedang dibuka'):
                st.warning(f'Dataset yang akan dihapus: {chosen}')
                confirm=st.checkbox('Saya yakin ingin menghapus dataset ini',key=f'confirm_{chosen}')
                if st.button('Hapus dataset terpilih',disabled=not confirm):
                    storage.delete_trial(chosen);st.rerun()
        st.divider()
        st.markdown('#### Cadangan, pemulihan, dan hapus semua')
        st.caption('Dataset lama dari folder V5/V6 tidak otomatis muncul di folder versi baru karena database SQLite tersimpan lokal. Impor cadangan JSON atau salin v60_data.sqlite3 sebelum menjalankan versi ini.')
        if names:
            export=[]
            for name in names:
                metadata,df0=load_trial(name)
                export.append({'id':name,'metadata':metadata,'observations':df0.to_dict('records')})
            st.download_button('Unduh cadangan semua dataset (.json)',json.dumps(export,ensure_ascii=False,indent=2).encode(),file_name='v60_backup_dataset.json',mime='application/json')
        restore=st.file_uploader('Pulihkan dataset dari cadangan JSON',type=['json'],key='restore_json')
        if restore and st.button('Impor cadangan dataset'):
            try:
                items=json.load(restore)
                if not isinstance(items,list):raise ValueError('Format cadangan harus berupa daftar dataset.')
                for item in items:
                    key0=str(item['id']).strip()
                    if not key0:raise ValueError('Kode dataset kosong.')
                    valid=engine.validate_observations(pd.DataFrame(item['observations']))
                    storage.save_trial(key0,item['metadata'],valid.to_dict('records'))
                st.success(f'{len(items)} dataset berhasil dipulihkan.');st.rerun()
            except Exception as ex:st.error(f'Gagal impor cadangan: {ex}')
        if names:
            with st.expander('Hapus SEMUA dataset (tindakan permanen)'):
                st.warning(f'Akan menghapus {len(names)} dataset dan menonaktifkan model. Unduh cadangan terlebih dahulu.')
                confirm_all=st.checkbox('Saya mengerti seluruh dataset akan dihapus',key='confirm_all')
                if st.button('Hapus seluruh dataset',disabled=not confirm_all):
                    for name in storage.list_trials():storage.delete_trial(name)
                    storage.deactivate_model();st.rerun()
    with tab2:
        st.subheader('Kalibrasi dari data pengamatan')
        records=trial_stats()
        if records:
            summary=pd.DataFrame(records)
            st.dataframe(summary.rename(columns={'dataset':'Dataset','volume_ml':'Volume (mL)','k':'k (menit⁻¹)','rmse':'RMSE (°C)','simulated':'Dummy?','n':'Titik'}),hide_index=True,use_container_width=True)
            options=[r['dataset'] for r in records]
            selected=st.multiselect('Dataset untuk membentuk model',options,default=options,help='Semua dataset dipilih otomatis. Hapus pilihan yang tidak ingin disertakan; minimal dua volume berbeda.')
            chosen_records=[r for r in records if r['dataset'] in selected]
            fitted=engine.fit_volume_model(chosen_records) if len(chosen_records)>=2 else None
            if fitted:
                st.latex(r'k(V)=k_{ref}\left(\frac{V_{ref}}{V}\right)^\alpha')
                a,b,c=st.columns(3)
                a.metric('k referensi',f"{fitted['k_ref']:.5f} /menit")
                b.metric('Eksponen α',f"{fitted['alpha']:.4f}")
                c.metric('Cakupan',f"{fitted['min_v']:.0f}–{fitted['max_v']:.0f} mL")
                xs=np.linspace(fitted['min_v'],fitted['max_v'],150)
                ys=fitted['k_ref']*(fitted['v_ref']/xs)**fitted['alpha']
                fig=go.Figure()
                fig.add_trace(go.Scatter(x=xs,y=ys,name='Regresi k(V)',line=dict(color='#8a5b39',width=3)))
                fig.add_trace(go.Scatter(x=[r['volume_ml'] for r in chosen_records],y=[r['k'] for r in chosen_records],mode='markers+text',text=[r['dataset'] for r in chosen_records],textposition='top center',name='Pengamatan',marker=dict(size=11,color='#3c8a79')))
                fig.update_layout(template='plotly_white',height=340,xaxis_title='Volume kopi (mL)',yaxis_title='Konstanta k (menit⁻¹)',margin=dict(l=10,r=10,t=20,b=15))
                st.plotly_chart(fig,use_container_width=True)
                any_sim=any(r['simulated'] for r in chosen_records)
                if any_sim:st.warning('Pilihan ini mencakup dataset dummy. Hasil hanya untuk demonstrasi, bukan validasi empiris.')
                if len(chosen_records)==2:st.caption('Dua titik hanya menghasilkan interpolasi awal; belum dapat menguji generalisasi model.')
                if st.button('Simpan & gunakan kalibrasi',type='primary',use_container_width=True):
                    storage.save_model(dict(kind='power',**fitted,trials=selected,has_simulation=any_sim))
                    st.success('Kalibrasi tersimpan. Kalkulator akan menggunakannya otomatis dalam rentang volume tersebut.')
            else:st.info('Pilih minimal dua dataset dengan volume berbeda untuk membentuk model k(V).')
        else:st.info('Belum ada dataset valid. Tambahkan pengamatan di tab Dataset & editor.')
        if storage.get_active():
            if st.button('Nonaktifkan kalibrasi · kembali ke simulasi umum'):
                storage.deactivate_model();st.rerun()

else:
    hero('Numerical methods','Dari resep menjadi angka.','Semua metode memakai parameter hasil hitung terakhir di Kalkulator Kopi. Iterasi, grafik, dan galat dapat diperiksa langsung.')
    calc=st.session_state.calc
    if not calc:
        st.info('Buka Kalkulator Kopi, isi resep, lalu klik Hitung waktu minum. Hasilnya akan otomatis tersedia di sini.')
    else:
        st.subheader('01 · Resep yang sedang dibuktikan')
        st.info(f"**Input kalkulator terakhir:** {calc['coffee']:g} g kopi · rasio 1:{calc['ratio']:g} · air {calc['water']:.1f} g · volume {calc['volume']:.1f} mL · model **{calc['source']}**. Hasil numerik di bawah hanya untuk input ini, bukan untuk dataset tertentu secara terpisah.")
        if calc.get('model'):
            st.caption('Dataset yang membentuk model k(V): '+', '.join(calc['model'].get('trials',[])))
        st.caption('Tahap 1: regresi data pengamatan → k(V). Tahap 2: k(V) pada resep aktif → persamaan pendinginan. Tahap 3: Euler/RK4 menghitung suhu; Newton-Raphson mencari waktu target.')
        st.subheader('02 · Parameter yang digunakan')
        cols=st.columns(4)
        cols[0].metric('Volume',f"{calc['volume']:.1f} mL")
        cols[1].metric('Suhu awal',f"{calc['t0']:.2f}°C")
        cols[2].metric('Suhu ruangan',f"{calc['ambient']:.1f}°C")
        cols[3].metric('Konstanta k',f"{calc['k']:.5f} /menit")
        st.caption(f"Sumber: {calc['source']} · {calc['initial_source']}")
        st.latex(r'\frac{dT}{dt}=-k(T-T_\infty)\qquad T(t)=T_\infty+(T_0-T_\infty)e^{-kt}')
        st.subheader('03 · Perbandingan Euler, RK4, dan analitik')
        step=st.select_slider('Ukuran langkah numerik Δt (menit)',options=[.1,.25,.5,1.,2.],value=.5)
        w=calc['w'];end=max(18.,min(65.,(w.get('end') or 15.)+6))
        num=engine.integrate(calc['t0'],calc['ambient'],calc['k'],step,end)
        st.plotly_chart(graph(calc['t0'],calc['ambient'],calc['k'],calc['lo'],calc['hi'],w,compare=True,step=step),use_container_width=True)
        a,b=st.columns(2)
        a.metric('Galat maksimum Euler',f"{num.euler_abs_error.max():.6f}°C")
        b.metric('Galat maksimum RK4',f"{num.rk4_abs_error.max():.8f}°C")
        with st.expander('Buka tabel iterasi Euler, RK4 dan galat'):
            st.dataframe(num,use_container_width=True,hide_index=True)
            st.download_button('Unduh tabel numerik CSV',num.to_csv(index=False).encode(),file_name='v60_iterasi_euler_rk4.csv',mime='text/csv')
        st.subheader('04 · Newton-Raphson: waktu target')
        a,b,c=st.columns(3)
        a.metric(f"Mencapai {calc['hi']:.0f}°C",mins(w.get('start')))
        b.metric(f"Mencapai {calc['lo']:.0f}°C",mins(w.get('end')))
        c.metric('Jendela konsumsi',mins(w.get('duration')))
        for target,rows,result in [(calc['hi'],w.get('start_steps'),w.get('start')),(calc['lo'],w.get('end_steps'),w.get('end'))]:
            with st.expander(f'Iterasi Newton-Raphson untuk {target:.0f}°C'):
                st.latex(r't_{n+1}=t_n-\frac{T(t_n)-T_{target}}{-k[T(t_n)-T_\infty]}')
                if rows is not None and not rows.empty:
                    st.dataframe(rows,use_container_width=True,hide_index=True)
                    fig=go.Figure(go.Scatter(x=rows.iteration,y=rows.step_error,mode='lines+markers',line=dict(color='#8a5b39')))
                    fig.update_layout(template='plotly_white',height=250,yaxis_type='log',xaxis_title='Iterasi',yaxis_title='|t(n+1) − t(n)| (menit)',margin=dict(l=15,r=15,t=15,b=10))
                    st.plotly_chart(fig,use_container_width=True)
                else:st.caption('Target sudah tercapai pada t=0 atau tidak dapat dicapai dalam model.')
                if result is not None and calc['ambient']<target<calc['t0']:
                    exact=math.log((calc['t0']-calc['ambient'])/(target-calc['ambient']))/calc['k']
                    st.write(f'Newton-Raphson: **{result:.8f} menit** · Analitik: **{exact:.8f} menit** · Selisih: **{abs(result-exact):.3e} menit**')
        st.subheader('05 · Kesimpulan numerik untuk hasil halaman pertama')
        st.write(f"Untuk resep **{calc['coffee']:g} g** dengan rasio **1:{calc['ratio']:g}**, model **{calc['source'].lower()}** menggunakan volume **{calc['volume']:.1f} mL** dan konstanta pendinginan **{calc['k']:.5f} menit⁻¹**. Perkiraan masuk rentang suhu {calc['lo']:g}–{calc['hi']:g}°C adalah **{mins(w.get('start'))}**, dengan durasi **{mins(w.get('duration'))}**.")
        st.caption('Perbandingan dengan solusi analitik menguji ketelitian algoritma, bukan membuktikan akurasi prediksi terhadap pengamatan nyata. Validasi empiris membutuhkan data independen.')
        st.info('**Makna perbedaan metode:** regresi memperkirakan k dari pengamatan; Euler dan RK4 menghitung kurva suhu dengan langkah diskret; Newton-Raphson menentukan waktu mencapai suhu batas. Ketiganya bukan tiga resep atau tiga model volume.')
