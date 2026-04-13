
def func_a(x_1234, y_5678):
    {{inferred_name}} = x_1234 + y_5678
    {{inferred_name}} = {{inferred_name}} * 2
    return {{inferred_name}}

def func_b(data_xyzw):
    result = []
    for i in range(len(data_xyzw)):
        temp = data_xyzw[i] * 3
        result.append(temp)
    return result

class Class_QWERTY:
    def __init__(self, val_asdf):
        self.val_asdf = val_asdf
    
    def method_zxcv(self, param_uiop):
        return self.val_asdf + param_uiop
