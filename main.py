"""
Servidor de monitoreo de sensores en tiempo real - VERSIÓN CORREGIDA
"""
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse
from contextlib import asynccontextmanager
import asyncio
import random
import json
from datetime import datetime
from typing import List
import uvicorn

# Almacenar conexiones activas
class ConnectionManager:
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        print(f"✅ Nueva conexión. Total: {len(self.active_connections)}")
    
    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
        print(f"❌ Conexión cerrada. Total: {len(self.active_connections)}")
    
    async def broadcast(self, message: dict):
        """Enviar mensaje a todos los clientes conectados"""
        disconnected = []
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except:
                disconnected.append(connection)
        
        # Limpiar conexiones desconectadas
        for connection in disconnected:
            self.disconnect(connection)

manager = ConnectionManager()

# Simulación de datos de sensores
class SensorSimulator:
    def __init__(self):
        self.temperature = 22.0
        self.humidity = 50.0
        self.pressure = 1013.25
        self.co2 = 400
    
    def generate_data(self):
        """Generar nuevos datos de sensores simulados"""
        # Variaciones realistas
        self.temperature += random.uniform(-0.5, 0.5)
        self.temperature = max(15, min(30, self.temperature))
        
        self.humidity += random.uniform(-2, 2)
        self.humidity = max(30, min(80, self.humidity))
        
        self.pressure += random.uniform(-1, 1)
        self.pressure = max(1000, min(1030, self.pressure))
        
        self.co2 += random.randint(-10, 20)
        self.co2 = max(350, min(1200, self.co2))
        
        return {
            "timestamp": datetime.now().isoformat(),
            "temperature": round(self.temperature, 2),
            "humidity": round(self.humidity, 1),
            "pressure": round(self.pressure, 2),
            "co2": self.co2,
            "alerts": self.check_alerts()
        }
    
    def check_alerts(self):
        """Verificar condiciones de alerta"""
        alerts = []
        if self.temperature > 28:
            alerts.append(f"ALTA TEMPERATURA: {self.temperature}°C")
        if self.temperature < 18:
            alerts.append(f"BAJA TEMPERATURA: {self.temperature}°C")
        if self.humidity > 70:
            alerts.append(f"ALTA HUMEDAD: {self.humidity}%")
        if self.co2 > 1000:
            alerts.append(f"ALTO CO2: {self.co2} ppm")
        return alerts

sensor_sim = SensorSimulator()

# Lifespan manager para startup/shutdown
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    print("🚀 Iniciando sistema de monitoreo...")
    asyncio.create_task(broadcast_sensor_data())
    yield
    # Shutdown
    print("🛑 Deteniendo sistema de monitoreo...")

# Inicializar FastAPI con lifespan
app = FastAPI(
    title="Sistema de Monitoreo en Tiempo Real",
    description="Dashboard para monitoreo de sensores ambientales",
    version="1.0.0",
    lifespan=lifespan
)

# Montar archivos estáticos
app.mount("/static", StaticFiles(directory="static"), name="static")

# Rutas HTTP
@app.get("/", response_class=HTMLResponse)
async def get_homepage():
    """Servir la página principal - CORREGIDO con encoding utf-8"""
    with open("static/index.html", "r", encoding="utf-8") as f:
        return f.read()

@app.get("/api/current")
async def get_current_data():
    """Endpoint para obtener datos actuales (REST)"""
    return sensor_sim.generate_data()

@app.get("/api/health")
async def health_check():
    """Endpoint de salud del sistema"""
    return {
        "status": "healthy",
        "connections": len(manager.active_connections),
        "timestamp": datetime.now().isoformat()
    }

# WebSocket para datos en tiempo real
@app.websocket("/ws/sensors")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    
    try:
        # Enviar datos cada segundo
        while True:
            data = sensor_sim.generate_data()
            await websocket.send_json(data)
            await asyncio.sleep(1)
            
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        print(f"⚠️ Error en WebSocket: {e}")
        manager.disconnect(websocket)

# Tarea en segundo plano para broadcast
async def broadcast_sensor_data():
    """Broadcast de datos a todos los clientes cada 2 segundos"""
    while True:
        try:
            data = sensor_sim.generate_data()
            await manager.broadcast(data)
            await asyncio.sleep(2)
        except Exception as e:
            print(f"⚠️ Error en broadcast: {e}")
            await asyncio.sleep(5)  # Esperar antes de reintentar

if __name__ == "__main__":
    print("=" * 50)
    print("SISTEMA DE MONITOREO EN TIEMPO REAL")
    print("=" * 50)
    print("🌐 Servidor corriendo en: http://localhost:8000")
    print("📊 Dashboard: http://localhost:8000")
    print("🔌 WebSocket: ws://localhost:8000/ws/sensors")
    print("📡 API REST: http://localhost:8000/api/current")
    print("=" * 50)
    
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )