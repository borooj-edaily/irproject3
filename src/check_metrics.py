from evaluate import metrics,evaluate
from math import isclose
assert metrics(['a','b'],{'a':2,'b':1})==[.2,1,1]
assert metrics(['a'],{'a':0})==[0,0,0]
assert metrics(['a','b'],{'a':0,'b':2})[1]==.5
assert isclose(metrics(['a','b'],{'a':0,'b':2})[2],.63092975357)
assert metrics(['b'],{'a':2,'b':1})[1]==.5
print('PASS metric fixtures')
