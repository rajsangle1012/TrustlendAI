"""Run in a dedicated process from the project root."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend"))
from preview import app
from fastapi.testclient import TestClient
with TestClient(app,base_url="https://example.org") as client:
    assert client.get("/healthz").json()["ready"]
    assert "rapidocr" not in sys.modules and "cv2" not in sys.modules
    assert "Reviewer preview" in client.get("/login").text
    for user,password,count in [("lender1","ReviewDemo8!",15),("borrower03","BorrowDemo8!",1)]:
        res=client.post("/api/auth/login",json=dict(email=user+"@trustlend.test",password=password))
        assert "Secure" in res.headers["set-cookie"]
        assert len(client.get("/api/state").json()["loans"])==count
        assert client.get("/api/evidence/TL-1003").json()["facts"]
        assert client.get("/api/evidence/TL-1016").status_code==403
        assert "94/100" in client.post("/api/ask/TL-1003",json={"text":"Explain both scores"}).json()["text"]
        for path in ["journal/TL-1003","file","loans/TL-1003","auth/register","live","showcase","loans"]:
            assert client.post("/api/"+path,json={}).status_code==403
        assert client.put("/api/profile",json={}).status_code==403
        assert client.post("/api/logout",json={}).is_success
print("Preview passed")
with TestClient(app,base_url="https://example.org") as client:
    for n in range(1,5):
        assert client.post("/api/auth/login",json=dict(email=f"lender{n}@trustlend.test",password="ReviewDemo8!")).is_success
        cases = client.get("/api/state").json()["loans"]
        assert len(cases)==15
        for case in cases:
            assert client.get("/api/evidence/"+case["id"]).json()["facts"]
            for file in case["snapshot"]["files"].values():
                assert client.get("/api/file/"+file["id"]).content
print("All 60 evidence views and their attachments passed")
