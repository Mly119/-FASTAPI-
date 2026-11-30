from fastapi import FastAPI

app=FastAPI()

@app.get("/")
def read_root():
    return {"Hello":"World"}

@app.get("/items/{item_id}")
def read_item(item_id:int,q:str=None):
    return {"item_id":item_id,"q":q}
    
@app.get("/user/hello")
def print_message():
    return {"msg":"我正在学习FASTAPI"}