"""Fresh-output regression, identity ties and deliberate perturbations for WP4."""
from collections import Counter
from decimal import Decimal as D
import hashlib
import json
import unittest

from analysis.fresh import output_dir
from analysis.synthesis import ROOT, groups, read, member, stability
from analysis.endpoints import simultaneous
from analysis.r8_core import check_ids, directed, spacing, points, trajectory, pair_result
from analysis.r8_diagnostics import deficit, robust, thin
from analysis.r8_policy import distinct, merge, VOC, LVIS, prior_rows, excluded_grids

BASE=output_dir()
# Computed only on the unaltered R7 companion replay. Never used in calculation.
PRIOR = {
    'candidates':'bbe925f4f2d63abba82ccaf005beba1985c8bab410246e775c827201a19d267b',
    'bundle_outcomes':'48a55b48f4566628d2ac61dc7075781b8e171435e91654ec1126088a96129178',
    'stability':'87b51b12a8bc3c0283f08d998486fa200b836818efc941311c09d10ab2548705',
    'A':'7faa09df1ded664af9b54f3e5b45e3cdd7db7e71449f5ce115bf1bd10bbd49d5',
    'B':'92cd13b73d0140a63ef8f013381f3fad4bd127276fee239b1ab7aa1fdc8dab2b',
    'C':'bfd6ec7136e90c01dad2411cfd308aefbe75aef1644f9bca191beb18e44932b9'
}


def snapshot(rows):
    fields=('key report_id family budget tier anchor real_id assisted_id result lower_id upper_id '
            'lower upper target real_min assisted_min real_score assisted_score grouping bundle keys '
            'required endpoints real_support assisted_support missing_coordinates real_passing '
            'assisted_passing id scenario outcomes minima').split()
    data=sorted([[x.get(k,'') for k in fields] for x in rows])
    return hashlib.sha256(json.dumps(data,separators=(',',':')).encode()).hexdigest()


def grid(values,key='fixture',orientation='higher',scale='100'):
    common={f:'same' for f in 'report_id family benchmark task split classes metric unit model variant cohort regime'.split()}
    return [dict(**common,key=key,budget=str(n),real=str(r),assisted=str(s),real_id=key+'r'+str(n),
                 assisted_id=key+'s'+str(n),scale=scale,orientation=orientation,
                 digits_real='2',digits_assisted='2') for n,r,s in values]


def table(name):
    return read(BASE/('r8_'+name+'.csv'))


class AnalysisTests(unittest.TestCase):
    def test_identity_snapshot_and_delta(self):
        prior={x['retained_report'] for x in read('provenance/r6/candidate_decisions.csv') if x['retained_report']}
        historical=prior_rows()
        archive=excluded_grids()
        radii=json.loads((ROOT/'config/release.yaml').read_bytes())['stress_pp']
        for design,digest in PRIOR.items():
            data=read(BASE/(design+'.csv'))
            if design=='C':
                data=[x for x in data if x['report_id'] in prior and x['key'] not in LVIS]
            if design in ('A','C','candidates'):
                data.extend(historical['C' if design=='C' else 'A'])
            if design=='stability':
                for k in sorted(VOC):
                    data.extend(x for x,w in stability([archive[k]],k,radii))
            self.assertEqual(snapshot(data),digest,design)
        delta=read(BASE/'delta_by_id.csv')
        self.assertEqual(Counter(x['change'] for x in delta),
                         dict(added=51,restored=4,removed=15,retained=952+438+7643+400))
        fresh=[x for x in delta if x['change']=='added']
        self.assertEqual({x['design'] for x in fresh},{'C'})
        self.assertEqual(Counter((x['tier'],x['result']) for x in fresh),
            {('qualified','gain'):25,('qualified','decline'):2,
             ('practical_only','gain'):22,('practical_only','decline'):2})
        restored=[x for x in delta if x['change']=='restored']
        self.assertEqual({x['key'] for x in restored},LVIS)
        self.assertTrue(all(x['design']=='C' and x['result']=='gain' and x['tier']=='qualified'
                            and not x['prior_result'] and not x['prior_tier'] for x in restored))
        removed=[x for x in delta if x['change']=='removed']
        self.assertEqual({x['key'] for x in removed},VOC)
        self.assertEqual(Counter((x['design'],x['prior_result']) for x in removed),
            {('A','smaller'):2,('A','same'):1,('C','gain'):9,('C','decline'):3})
        self.assertTrue(all(x['prior_tier']=='qualified' and not x['result'] and not x['tier'] for x in removed))
        # Neither the tier nor the source pairing can be hidden by an unchanged count.
        def projection(x,prior=False):
            prefix='prior_' if prior else ''
            return tuple(x.get(f,'') for f in ['key','report_id','family','real_id','assisted_id',
                        'anchor','lower_id','upper_id','keys','budget',prefix+'tier',prefix+'result'])
        for design in ('A','B','C','original','combined'):
            active=read(BASE/((design if design in ('A','B','C') else 'bundle_outcomes')+'.csv'))
            want=Counter(projection(dict(x,key=x.get('key') or x['bundle'])) for x in active
                         if x.get('grouping',design)==design)
            self.assertEqual(Counter(projection(x) for x in delta
                if x['design']==design and x['change']!='removed'),want)
            self.assertEqual(Counter(projection(x,True) for x in removed if x['design']==design),
                             Counter(projection(x) for x in historical.get(design,[])))
        flags=read('provenance/r8/sensitivity_flags.csv')
        self.assertEqual({(x['key'],x['real_id'],x['assisted_id'],x['direction'],x['practical_only']) for x in flags},
            {(x['key'],x['real_id'],x['assisted_id'],x['result'],str(int(x['tier']=='practical_only'))) for x in fresh})
        self.assertEqual(Counter(x['state'] for x in table('candidates')),
                         dict(eligible=952,residual_excluded=195,control_excluded=1,unassessed=16))

    def test_swapped_labels_rejected_and_alias_collapsed(self):
        x=dict(key='u',result='same',tier='qualified',real_id='r',assisted_id='s')
        y=dict(x,key='v',result='smaller',tier='practical_only',assisted_id='t')
        for f in ('tier','result'):
            edited=[dict(x,**{f:y[f]}),dict(y,**{f:x[f]})]
            with self.assertRaises(ValueError):
                check_ids([x,y],edited,['key'],['tier','result'])
        self.assertEqual(len(distinct([x,dict(x,key='spectral alias'),y])),2)
        with self.assertRaises(ValueError):
            distinct([x,dict(x,key='alias',result='smaller')])

    def test_anchor_nonmonotonicity_and_missingness(self):
        g=grid([(1,'52.5',50),(3,'60.8','61.9'),(5,'62.7',65),(10,'61.9',68)])
        z=trajectory(g)
        self.assertEqual((z['target'],z['real_min'],z['assisted_min'],z['saving_pct']),(D('61.9'),5,3,40))
        self.assertNotIn('B',z)
        self.assertEqual(trajectory(g[:-1]+[dict(g[-1],real='')])['result'],'unassessed')
        self.assertEqual(trajectory(grid([(1,4,''),(2,5,4)]))['result'],'unassessed')
        with self.assertRaises(ValueError):
            trajectory([dict(g[0],unit='different'),*g[1:]])
        with self.assertRaises(ValueError):
            trajectory([dict(g[0],scale='1'),*g[1:]])
        with self.assertRaises(ValueError):
            trajectory([dict(g[0],budget='0'),*g[1:]])

    def test_gap_equality_and_spacing(self):
        self.assertEqual([spacing(D(m),[D(b)])['spacing'] for m,b in [(2,1),(1849,925),(1,0)]],
                         ['half','above','absent'])
        self.assertEqual(spacing(D(3),[])['minimum_pct'],'')
        for mid,top in [('',6),('4',5),('4',6)]:
            z=trajectory(grid([(1,1,3),(2,2,mid),(3,5,top)]))
            self.assertEqual('B' in z,bool(mid and top>5))
            self.assertEqual(z['result'],'same')
            if 'B' in z:
                self.assertTrue(z['structural'] and 2<z['log']<z['linear']<3)
        row=next(x for x in table('resolution') if x['b']=='925' and x['real_min']=='1849')
        self.assertEqual(row['spacing'],'above')

    def test_direction_scale_and_deficit(self):
        for g in [grid([(1,10,9),(2,5,'5.5')],orientation='lower'),
                  grid([(1,'.10','.09'),(2,'.05','.055')],orientation='lower',scale='1')]:
            z=trajectory(g)
            self.assertEqual(z['result'],'shortfall')
            self.assertEqual(pair_result(g[0]),'gain')
            self.assertEqual(pair_result(g[1]),'decline')
            self.assertEqual(deficit(g,z['real_min'],z['target'])['deficit_pp'],D('.5'))
            self.assertEqual(points(g[0],directed(g[0],g[0]['assisted'],g[0]['real'])),1)
        self.assertEqual(deficit(grid([(1,5,4),(3,6,5)]),2,6)['support'],'gap')

    def test_simultaneous_and_required_companion(self):
        one=grid([(1,3,5),(2,4,1),(3,5,5)],'one')
        two=grid([(1,3,1),(2,4,5),(3,5,5)],'two')
        self.assertEqual(simultaneous(one+two,2)['assisted_min'],3)
        self.assertEqual(simultaneous(one,2)['result'],'unassessed')
        self.assertEqual(simultaneous(one+two[:-1]+[dict(two[-1],assisted='')],2)['result'],'unassessed')
        with self.assertRaises(ValueError):
            simultaneous(one+two[:-1],2)

    def test_same_cell_moves_once_and_gain_boundary(self):
        g=grid([(1,4,3),(2,5,5)])
        g[-1]['assisted_id']=g[-1]['real_id']
        answer=list(stability([g],'shared',['0.15']))[-1]
        self.assertEqual(answer[0]['outcomes'],'same')
        self.assertTrue(all(len(x)==3 for x in answer[1].values()))
        self.assertFalse(robust(D('.30'),D('.15')))
        self.assertTrue(robust(D('.30001'),D('.15')))
        boxes=table('feasible')
        self.assertEqual(len({(x['key'],x['radius']) for x in boxes}),244*7)
        row=next(x for x in table('bounds') if x['radius']=='0.15')
        fields='always switchable unresolved same uniform_ties shortfall robust robust_equal robust_earlier robust_either'
        self.assertEqual([int(row[k]) for k in fields.split()],[54,8,3,5,4,2,93,50,37,6])

    def test_fixed_cohort_and_direction(self):
        self.assertEqual(thin([1,2],'middle'),[1,2])
        self.assertEqual(thin([1,2,3,4,5],'middle'),[1,3,5])
        self.assertEqual(thin([1,2,3,4,5],'penultimate'),[1,4,5])
        bymode=groups(table('thinning'),'mode')
        self.assertEqual(len(bymode),7)
        self.assertEqual(len(bymode['full']),112)
        self.assertEqual(len({tuple(sorted(x['key'] for x in z)) for z in bymode.values()}),1)
        transition={x['mode']:x for x in table('transitions')}
        self.assertEqual([int(transition[m]['smaller']) for m in ['edges','middle','penultimate','full']],[16,29,41,43])
        self.assertEqual([int(transition['one'][f]) for f in ['lost','gained']],[2,17])
        self.assertEqual(sum(int(x['n']) for x in table('magnitude')),65)

    def test_policy_sets_intersection_and_substitutions(self):
        scenarios={(x['scenario'],x['population']):x for x in table('policy')}
        for name,smaller,n in [('primary',65,244),('omit_mpad',60,239),('omit_mpad_lin',60,237),
                               ('lin6',71,250),('lin7',72,251),('lin8',73,252),('omit_sky_nowruzi',12,132),
                               ('lin_original',67,247),('lin_original6',73,253),
                               ('lin_original7',74,254),('lin_original8',75,255)]:
            row=scenarios[name,'comparable']
            self.assertEqual((int(row['A_smaller']),int(row['A'])),(smaller,n))
        self.assertEqual(scenarios['omit_ghiasi_lvis_stopping','comparable']['C'],'3697')
        self.assertEqual(scenarios['exposure_no_sky','comparable']['uniform_same'],'25')
        self.assertEqual(scenarios['additions_only','practical_only']['C_decline'],'2')
        self.assertEqual(merge({'f':{1,2},'g':{2,3}},['f','g']),{1,2,3})
        operations=table('operations')
        def changed(scenario,operation):
            return {x['key'] for x in operations if x['scenario']==scenario and x['operation']==operation}
        self.assertEqual(changed('rein_appendix','substitute'),{'SkyScenes-3-1','SkyScenes-3-2'})
        self.assertEqual(len(changed('lin8','add')),8)
        self.assertEqual(changed('lin_original','add'),VOC)
        self.assertEqual(changed('lin_original8','add'),VOC|changed('lin8','add'))
        self.assertEqual(changed('omit_lvis_copy_paste','exclude'),LVIS)
        self.assertEqual(changed('preapproval','exclude'),LVIS)
        self.assertEqual(changed('preapproval','add'),set(excluded_grids()))
        self.assertEqual(changed('add_tmi_ablation_backbone','add'),set(excluded_grids())-VOC)
        for name,practical,comparable in [
                ('primary',(7698,5844,1695,159),(3701,2647,953,101)),
                ('omit_additions',(7647,5797,1691,159),(3674,2622,951,101)),
                ('add_tmi_ablation_backbone',(7722,5862,1701,159),(3701,2647,953,101)),
                ('omit_lvis_copy_paste',(7694,5840,1695,159),(3697,2643,953,101)),
                ('lin_original',(7710,5853,1698,159),(3713,2656,956,101)),
                ('preapproval',(7730,5867,1704,159),(3709,2652,956,101))]:
            for pop,expected in [('practical',practical),('comparable',comparable)]:
                row=scenarios[name,pop]
                self.assertEqual(tuple(int(row[f]) for f in ('C','C_gain','C_decline','C_tie')),expected)
                self.assertEqual(row['B'],scenarios['primary',pop]['B'])
                self.assertEqual(row['A'],scenarios['lin_original' if name in ('lin_original','preapproval')
                                                     else 'primary',pop]['A'])
        for x in table('alternatives'):
            if x['key'].startswith('R8-TMI'):
                self.assertIn(x['scenario'],('add_tmi_ablation_backbone','preapproval'))
                self.assertFalse(x['A'] or x['B'])
                self.assertIn(x['C'],('gain','decline'))

    def test_generated_claim_keys_and_dictionary(self):
        numbers=json.loads((BASE/'numbers.json').read_bytes())
        values=(BASE/'r8_values.tex').read_text(encoding='utf8').splitlines()
        claims=table('claims')
        self.assertEqual(len(claims),len(numbers))
        self.assertEqual(set(numbers),{x['id'] for x in claims})
        self.assertEqual([numbers['r8.earlier.'+x] for x in ['q1','median','q3']],[50,80,90])
        self.assertEqual(values,[r'\expandafter\def\csname rOne.'+x['id']+r'\endcsname{'+x['printed']+'}' for x in claims])
        for x in claims:
            self.assertEqual(D(str(numbers[x['id']])),D(x['printed']))
            self.assertTrue(x['selector'] and (BASE/x['basis'].split('/')[-1]).is_file())
        for name,rows in groups(table('dictionary'),'file').items():
            self.assertEqual([x['field'] for x in rows],list(read(BASE/name)[0]))

