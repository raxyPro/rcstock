# --- bootstrap: Agent root on sys.path, .env loaded, rcstock/libs importable ---
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.abspath(_os.path.join(_os.path.dirname(__file__), "..")))
import agent_env  # noqa: E402
# -------------------------------------------------------------------------------
def head_n_shoulders(hist):  
    support_threshold = 0.004  
    shoulder_threshold = 0.01  
    head_threshold = 0.004  
    support = hist[-1]  
    shoulder1 = 0  
    support2 = 0  
    head = 0  
    support3 = 0  
    shoulder2 = 0  
    support4 = 0  
    # Work backwards to identify head and shoulders pattern  
    for d in range(0,len(hist)):  
        price = hist[-1-d]  
        # Breaks pattern if price dips below theoretical support  
        if price < support * (1-support_threshold):  
            return False  
        # Start by finding first shoulder level,  
        # must exceed specified threshold above support level  
        elif not support2 \
        and price > support * (1+shoulder_threshold) \
        and price > shoulder1:  
            shoulder1 = price  
        # Descending from first shoulder, retests support level  
        # (record lowest level reached within threshold)  
        elif shoulder1 and not head \
        and price < support * (1+support_threshold) \
        and price > support * (1-support_threshold) \
        and (not support2 or price < support2):  
            support2 = price  
        # Ascending again past height of previous shoulder,  
        # record highest head level  
        elif support2 and not support3 \
        and price > shoulder1 * (1+head_threshold) \
        and price > head:  
            head = price  
        # Retest support level again  
        elif head and not shoulder2 \
        and price < support * (1+support_threshold) \
        and price > support * (1-support_threshold) \
        and (not support3 or price < support3):  
            support3 = price  
        # Breaks pattern if next shoulder exceeds head  
        elif support3 and not support4 \
        and price > head:  
            return False  
        # Instead it just needs to exceed threshold above support level again  
        elif support3 and not support4 \
        and price > support * (1+shoulder_threshold) \
        and price > shoulder2:  
            shoulder2 = price  
        # Pattern started by entering in from below support level  
        elif shoulder2 \
        and price < support * (1-head_threshold):  
            return support - (head - price) # Price target?  
        # End of the line, nothing found...  
        elif d == len(hist):  
            return False  