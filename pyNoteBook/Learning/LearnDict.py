def dict1():
    a={}
    print(a)

    a={a:b for (a,b) in zip(range(100),range(10))}
    print(a)

import numpy as np
a = np.array(100)
print(type(a))