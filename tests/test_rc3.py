import unittest
from core.context import compact_turn, size
from core.recovery import Recovery

class TestRC3(unittest.TestCase):
    def test_compaction_preserves_last_pair(self):
        base = [{'role':'system','content':'s'}, {'role':'user','content':'tarefa'}]
        pair = [{'role':'assistant','tool_calls':[{'function':{'name':'read_file','arguments':{'path':'a.py'}}}]}, {'role':'tool','content':'x'*1000}]
        last = [{'role':'assistant','content':'nova'}, {'role':'tool','content':'erro recente'}]
        result = compact_turn(base, base+pair*5+last, 'estado', 500)
        self.assertLessEqual(size(result),500)
        self.assertEqual(result[-2:],last)
        self.assertEqual(result[1],base[-1])
        self.assertEqual(result[2]['content'],'estado')
        result2 = compact_turn(base, result+pair*5+last,'estado novo',500)
        self.assertEqual(result2[-2:],last)
    def test_recovery_sequence(self):
        r = Recovery(prompt='Crie um arquivo contendo um erro de execução. Execute-o, corrija-o e execute novamente.')
        args={'path':'a.py'}
        write={'success':True,'result':{'changed':True}}
        ok={'success':True,'result':{'passed':True}}
        r.observe('write_file',args,write)
        r.observe('run_python',args,ok)
        self.assertTrue(r.missing())
        r.observe('run_python',args,{'success':True,'result':{'passed':False,'output':'erro'}})
        r.observe('edit_file',args,write)
        r.observe('run_python',args,ok)
        self.assertFalse(r.missing())
