import io
import os
import tempfile
import unittest
from datetime import timedelta
from unittest.mock import patch

# Tests always use disposable data and keys.
sandbox=tempfile.TemporaryDirectory()
os.environ['RASA_DATA']=sandbox.name
for key in ('DATABASE_URL','GROQ_API_KEY','RENDER','RASA_HOSTED','S3_BUCKET'):
    os.environ.pop(key,None)
from PIL import Image
from fastapi.testclient import TestClient
from server.main import app
from server import vision
from server.db import db
from server.nutrition import today
import httpx

DAY=today()
BIO=dict(weight_kg=70,height_cm=170,activity_level='moderate',goal_type='maintain',macro_mode='general')
def creds(name):
    return dict(email=name+'@example.test',password='tes-jurnal-2026',birth_date=str(DAY.replace(year=DAY.year-30)),
                gender='male',disclaimer=True)

def picture(size=200):
    buf=io.BytesIO()
    Image.new('RGB',(size,120),'orange').save(buf,'JPEG')
    return ('food.jpg',buf.getvalue(),'image/jpeg')

class Workflow(unittest.TestCase):
    def setUp(self):
        self.context=TestClient(app)
        self.client=self.context.__enter__()
        self.name=self._testMethodName
        self.token=self.call('post','/auth/register',json=creds(self.name)).json()
        self.headers=dict(Authorization='Bearer '+self.token['access_token'])
        self.meal=dict(logged_date=str(DAY),meal_type='lunch',items=[dict(food_id='AP001',weight_g=150)])
    def tearDown(self):
        self.context.__exit__(None,None,None)
    def call(self,verb,route,**kwargs):
        return getattr(self.client,verb)('/api/v1'+route,**kwargs)
    def req(self,verb,route,**kwargs):
        return self.call(verb,route,headers=self.headers,**kwargs)
    def dashboard(self):
        return self.req('get','/dashboard/daily').json()
    def scan(self,size=200):
        return self.req('post','/meals/scan',data={'logged_date':str(DAY),'meal_type':'lunch'},files={'file':picture(size)})
    def test_access_and_refresh(self):
        self.assertEqual(self.call('get','/profile').status_code,401)
        self.assertEqual(self.call('post','/auth/login',json={'email':creds(self.name)['email'],'password':'incorrect'}).status_code,401)
        refresh={'refresh_token':self.token['refresh_token']}
        self.assertEqual(self.call('post','/auth/refresh',json=refresh).status_code,200)
        self.assertEqual(self.call('post','/auth/refresh',json=refresh).status_code,401)
        self.assertEqual(self.req('post','/auth/logout').status_code,200)
        self.assertEqual(self.req('get','/profile').status_code,401)
    def test_onboarding_and_target(self):
        for override in [{'disclaimer':False},{'birth_date':str(DAY.replace(year=DAY.year-15))}]:
            self.assertEqual(self.call('post','/auth/register',json={**creds('other'),**override}).status_code,422)
        a=self.req('post','/biometrics',json=BIO).json()
        self.assertEqual(a['energy']['bmr_kcal'],1617.5)
        self.assertEqual(a['energy']['target_calories'],2507)
        self.assertEqual(a['macronutrients']['carbs_g'],313.4)
        b=self.req('post','/biometrics',json={**BIO,'weight_kg':71,'macro_mode':'active','goal_type':'gain'}).json()
        self.assertAlmostEqual(b['macronutrients']['protein_g'],127.8)
        self.assertEqual(self.req('get','/targets/active').json()['target_id'],b['target_id'])
        self.assertIsNone(self.req('get','/dashboard/daily?date='+str(DAY-timedelta(days=1))).json()['target'])
        self.assertEqual(len(self.req('get','/references/scientific').json()),7)
    def test_manual_rollback_and_delete(self):
        bad={**self.meal,'items':self.meal['items']+[{'food_id':'missing','weight_g':1}]}
        self.assertEqual(self.req('post','/meals/manual',json=bad).status_code,422)
        self.assertEqual(len(self.dashboard()['meals']),0)
        out=self.req('post','/meals/manual',json=self.meal)
        self.assertEqual(out.status_code,201)
        self.assertEqual(self.dashboard()['consumed']['calories'],270)
        self.assertEqual(self.dashboard()['consumed']['carbs_g'],59.7)
        self.req('delete','/meals/'+out.json()['id'])
        self.assertEqual(self.dashboard()['consumed']['calories'],0)
    def test_nutrients_per_portion(self):
        oats=self.req('get','/foods/search?q=oats').json()[0]
        chicken=self.req('get','/foods/search?q=dada ayam panggang tanpa kulit').json()[0]
        shrimp=self.req('get','/foods/search?q=Udang, mentah').json()[0]
        self.assertEqual([oats['fiber_g'], chicken['fiber_g'], shrimp['fiber_g']], [10.6, 0, None])
        items=[{'food_id':food['id'],'weight_g':40} for food in (oats,chicken,shrimp)]
        result=self.req('post','/meals/manual',json={**self.meal,'items':items}).json()
        saved={r['food_id']:r for r in self.req('get','/meals/'+result['id']).json()['items']}
        self.assertEqual([saved[f['id']]['fiber_g'] for f in (oats,chicken,shrimp)], [4.24,0,None])
        for key in ('calories','carbs_g','protein_g','fat_g'):
            self.assertAlmostEqual(saved[oats['id']][key],oats[key]*.4,places=3)

    def test_optional_custom_fiber(self):
        food=dict(name='Uji label',calories=85,carbs_g=15,protein_g=4,fat_g=1)
        for values in ({},{'fiber_g':0},{'fiber_g':2.5}):
            result=self.req('post','/foods/custom',json={**food,**values})
            self.assertEqual(result.status_code,201)
            self.assertEqual(result.json()['fiber_g'],values.get('fiber_g'))
        self.assertEqual(self.req('post','/foods/custom',json={**food,'fiber_g':-1}).status_code,422)

    def test_manual_retry(self):
        payload={**self.meal,'request_id':'same-device-request-123'}
        first=self.req('post','/meals/manual',json=payload).json()
        second=self.req('post','/meals/manual',json=payload).json()
        self.assertEqual(first['id'],second['id'])
        self.assertEqual(self.dashboard()['consumed']['calories'],270)

    def test_private_foods_and_logs(self):
        f=self.req('post','/foods/custom',json=dict(name='Resep pribadi',calories=75,carbs_g=13,protein_g=3,fat_g=1)).json()
        m=self.req('post','/meals/manual',json=self.meal).json()
        second=self.call('post','/auth/register',json=creds('other-account')).json()
        self.headers={'Authorization':'Bearer '+second['access_token']}
        self.assertEqual(self.req('get','/foods/search?q=Resep').json(),[])
        self.assertEqual(self.req('post','/meals/manual',json={**self.meal,'items':[{'food_id':f['id'],'weight_g':50}]}).status_code,422)
        for verb in ['get','delete']:
            self.assertEqual(self.req(verb,'/meals/'+m['id']).status_code,404)
    def test_photo_review_and_quota(self):
        default=dict(item_name='Nasi putih',cooking_method='kukus',weight_g=150,optional=False,
                     calories=100,carbs_g=0,protein_g=0,fat_g=0)
        ai=[default,{**default,'item_name':'Saus rumah','calories':80,'optional':True}]
        import json
        def ollama(url,**kw):
            self.assertEqual(kw['json']['model'],vision.model_name())
            self.assertTrue(kw['json']['messages'][0]['images'][0])
            return httpx.Response(200,request=httpx.Request('POST',url),json={'message':{'content':json.dumps({'items':ai})}})
        with patch('server.vision.httpx.post',side_effect=ollama),patch.dict(os.environ,SCAN_LIMIT='1'):
            m=self.scan().json()
            self.assertEqual(m['status'],'draft')
            self.assertEqual(m['detected_items'][0]['calories'],270)
            self.assertEqual(m['detected_items'][1]['data_source_label'],'ai_estimate')
            self.assertEqual(self.scan().status_code,429)
        self.assertEqual(self.dashboard()['consumed']['calories'],0)
        self.assertEqual(len(self.dashboard()['drafts']),1)
        body={**self.meal,'items':[{'candidate':0,'weight_g':100},{'candidate':1,'weight_g':10}]}
        for _ in range(2):
            out=self.req('put','/meals/'+m['id']+'/confirm',json=body)
            self.assertEqual(out.status_code,200)
        self.assertEqual(self.dashboard()['consumed']['calories'],188)
        self.assertEqual(len(self.dashboard()['meals']),1)
    def test_invalid_photo_or_model(self):
        self.assertEqual(self.scan(801).status_code,422)
        with patch('server.vision.httpx.post',side_effect=httpx.ConnectError('offline')):
            self.assertEqual(self.scan().status_code,503)
        self.assertEqual(len(self.dashboard()['drafts']),0)
        with db() as c:
            self.assertEqual(c.one("SELECT attempts FROM scan_usage JOIN users ON users.id=scan_usage.user_id WHERE email=?",(creds(self.name)['email'],))['attempts'],0)

if __name__=='__main__':
    unittest.main()
