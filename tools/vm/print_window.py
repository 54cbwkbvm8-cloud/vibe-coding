"""Capture one pet window with PrintWindow; flag 2 = PW_RENDERFULLCONTENT."""
import ctypes, struct, sys
from ctypes import wintypes
user32=ctypes.windll.user32; gdi32=ctypes.windll.gdi32
class RECT(ctypes.Structure):
    _fields_=[("left",wintypes.LONG),("top",wintypes.LONG),("right",wintypes.LONG),("bottom",wintypes.LONG)]
WNDENUMPROC=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
user32.EnumWindows.argtypes=[WNDENUMPROC,wintypes.LPARAM]
user32.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowRect.argtypes=[wintypes.HWND,ctypes.POINTER(RECT)]
user32.IsWindowVisible.argtypes=[wintypes.HWND]; user32.IsWindowVisible.restype=wintypes.BOOL
user32.PrintWindow.argtypes=[wintypes.HWND,wintypes.HDC,wintypes.UINT]
user32.PrintWindow.restype=wintypes.BOOL
user32.GetWindowDC.argtypes=[wintypes.HWND]; user32.GetWindowDC.restype=wintypes.HDC
gdi32.CreateCompatibleDC.argtypes=[wintypes.HDC]; gdi32.CreateCompatibleDC.restype=wintypes.HDC
gdi32.CreateCompatibleBitmap.argtypes=[wintypes.HDC,ctypes.c_int,ctypes.c_int]; gdi32.CreateCompatibleBitmap.restype=wintypes.HBITMAP
gdi32.SelectObject.argtypes=[wintypes.HDC,wintypes.HGDIOBJ]
gdi32.GetDIBits.argtypes=[wintypes.HDC,wintypes.HBITMAP,wintypes.UINT,wintypes.UINT,ctypes.c_void_p,ctypes.c_void_p,wintypes.UINT]

def main():
    pid=int(sys.argv[1]); out=sys.argv[2]
    flag=int(sys.argv[3]) if len(sys.argv)>3 else 2
    best=None; area=0
    @WNDENUMPROC
    def cb(h,_):
        nonlocal best,area
        p=wintypes.DWORD(); user32.GetWindowThreadProcessId(h,ctypes.byref(p))
        if p.value==pid and user32.IsWindowVisible(h):
            r=RECT(); user32.GetWindowRect(h,ctypes.byref(r))
            a=(r.right-r.left)*(r.bottom-r.top)
            if a>area: best,area=h,a
        return True
    user32.EnumWindows(cb,0)
    r=RECT(); user32.GetWindowRect(best,ctypes.byref(r))
    w,h=r.right-r.left,r.bottom-r.top
    print("HWND",best,"SIZE",w,h,flush=True)
    hdc=user32.GetWindowDC(best); mem=gdi32.CreateCompatibleDC(hdc); bmp=gdi32.CreateCompatibleBitmap(hdc,w,h)
    old=gdi32.SelectObject(mem,bmp)
    ok=user32.PrintWindow(best,mem,flag)
    print("PRINTWINDOW",ok,"FLAG",flag,flush=True)
    class BIH(ctypes.Structure):
        _fields_=[("biSize",wintypes.DWORD),("biWidth",wintypes.LONG),("biHeight",wintypes.LONG),("biPlanes",wintypes.WORD),("biBitCount",wintypes.WORD),("biCompression",wintypes.DWORD),("biSizeImage",wintypes.DWORD),("biXPelsPerMeter",wintypes.LONG),("biYPelsPerMeter",wintypes.LONG),("biClrUsed",wintypes.DWORD),("biClrImportant",wintypes.DWORD)]
    class BI(ctypes.Structure):
        _fields_=[("bmiHeader",BIH),("bmiColors",wintypes.DWORD*3)]
    bi=BI(); bi.bmiHeader.biSize=ctypes.sizeof(BIH); bi.bmiHeader.biWidth=w; bi.bmiHeader.biHeight=-h; bi.bmiHeader.biPlanes=1; bi.bmiHeader.biBitCount=32
    buf=ctypes.create_string_buffer(w*h*4)
    gdi32.GetDIBits(mem,bmp,0,h,buf,ctypes.byref(bi),0)
    hs=14+ctypes.sizeof(BIH)
    with open(out,'wb') as f:
        f.write(b'BM'); f.write(struct.pack('<IHHI',hs+w*h*4,0,0,hs)); f.write(bytes(bi.bmiHeader)); f.write(buf.raw)
    print("SAVED",out,flush=True)
main()
