#!/usr/bin/env python3
import json
import sys
import asyncio
import paho.mqtt.client as mqtt
from typing import Dict, Any, List
import time
import logging

# 设置日志
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("smart-classroom-mcp")

class SmartClassroomMCPServer:
    def __init__(self):
        self.sensor_data = {
            'temperature': 25.0,
            'humidity': 60.0,
            'light': '正常',
            'updated_at': time.time()
        }
        
        # MQTT 配置
        self.mqtt_config = {
            'host': '39.96.163.93',
            'port': 8083,
            'device_id': 'anran'
        }
        
        self.mqtt_client = None
        self.setup_mqtt()
    
    def setup_mqtt(self):
        """初始化 MQTT 客户端"""
        try:
            logger.info("正在初始化 MQTT 连接...")
            self.mqtt_client = mqtt.Client(transport="websockets")
            self.mqtt_client.on_connect = self.on_mqtt_connect
            self.mqtt_client.on_message = self.on_mqtt_message
            self.mqtt_client.on_disconnect = self.on_mqtt_disconnect
            
            # 设置连接超时
            self.mqtt_client.connect_async(self.mqtt_config['host'], self.mqtt_config['port'])
            self.mqtt_client.loop_start()
            
            logger.info("MQTT 客户端初始化完成")
            
        except Exception as e:
            logger.error(f"MQTT 初始化失败: {e}")
    
    def on_mqtt_connect(self, client, userdata, flags, rc):
        """MQTT 连接回调"""
        if rc == 0:
            logger.info("MQTT 连接成功!")
            client.subscribe(f"{self.mqtt_config['device_id']}/sensor/+")
            client.subscribe(f"{self.mqtt_config['device_id']}/state/+")
        else:
            logger.error(f"MQTT 连接失败，错误码: {rc}")
    
    def on_mqtt_disconnect(self, client, userdata, rc):
        """MQTT 断开连接回调"""
        logger.warning(f"MQTT 连接断开，错误码: {rc}")
    
    def on_mqtt_message(self, client, userdata, msg):
        """MQTT 消息回调"""
        try:
            topic = msg.topic
            payload = msg.payload.decode()
            logger.info(f"收到 MQTT 消息: {topic} -> {payload}")
            
            if topic == f"{self.mqtt_config['device_id']}/sensor/dht11":
                parts = payload.split('_')
                if len(parts) == 2:
                    self.sensor_data['temperature'] = float(parts[0])
                    self.sensor_data['humidity'] = float(parts[1])
                    self.sensor_data['updated_at'] = time.time()
            elif topic == f"{self.mqtt_config['device_id']}/sensor/light":
                self.sensor_data['light'] = '较强' if payload == '1' else '较弱'
                self.sensor_data['updated_at'] = time.time()
                
        except Exception as e:
            logger.error(f"处理 MQTT 消息错误: {e}")
    
    def handle_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """处理 MCP 请求"""
        method = request.get("method")
        params = request.get("params", {})
        request_id = request.get("id", 1)
        
        logger.info(f"处理请求: {method}")
        
        try:
            if method == "initialize":
                return self.initialize(request_id, params)
            elif method == "tools/list":
                return self.list_tools(request_id)
            elif method == "tools/call":
                return self.call_tool(request_id, params)
            elif method == "resources/list":
                return self.list_resources(request_id)
            elif method == "resources/read":
                return self.read_resource(request_id, params)
            elif method == "ping":
                return self.ping(request_id)
            else:
                return self.error_response(request_id, "MethodNotFound", f"未知方法: {method}")
        except Exception as e:
            logger.error(f"处理请求错误: {e}")
            return self.error_response(request_id, "InternalError", str(e))
    
    def initialize(self, request_id: int, params: Dict) -> Dict:
        """初始化请求"""
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "protocolVersion": "2024-11-05",
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"listChanged": False},
                    "logging": {},
                    "prompts": {}
                },
                "serverInfo": {
                    "name": "smart-classroom-mcp",
                    "version": "1.0.0"
                }
            }
        }
    
    def list_tools(self, request_id: int) -> Dict:
        """列出可用工具"""
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "tools": [
                    {
                        "name": "control_light",
                        "description": "控制教室灯光开关 - 开灯或关灯",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "action": {
                                    "type": "string",
                                    "enum": ["on", "off"],
                                    "description": "开灯(on)或关灯(off)"
                                }
                            },
                            "required": ["action"]
                        }
                    },
                    {
                        "name": "control_beep", 
                        "description": "控制报警器开关 - 开启或关闭报警",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "action": {
                                    "type": "string", 
                                    "enum": ["on", "off"],
                                    "description": "开启报警(on)或关闭报警(off)"
                                }
                            },
                            "required": ["action"]
                        }
                    },
                    {
                        "name": "get_sensor_data",
                        "description": "获取智慧教室传感器数据 - 温度、湿度、光照",
                        "inputSchema": {
                            "type": "object",
                            "properties": {
                                "sensor_type": {
                                    "type": "string",
                                    "enum": ["all", "temperature", "humidity", "light"],
                                    "description": "要查询的传感器类型: all(全部), temperature(温度), humidity(湿度), light(光照)"
                                }
                            }
                        }
                    },
                    {
                        "name": "get_system_status",
                        "description": "获取系统状态和连接信息",
                        "inputSchema": {
                            "type": "object",
                            "properties": {}
                        }
                    }
                ]
            }
        }
    
    def call_tool(self, request_id: int, params: Dict) -> Dict:
        """调用工具"""
        name = params.get("name")
        arguments = params.get("arguments", {})
        
        logger.info(f"调用工具: {name} 参数: {arguments}")
        
        try:
            if name == "control_light":
                result = self.control_light(arguments)
            elif name == "control_beep":
                result = self.control_beep(arguments)
            elif name == "get_sensor_data":
                result = self.get_sensor_data(arguments)
            elif name == "get_system_status":
                result = self.get_system_status()
            else:
                return self.error_response(request_id, "ToolNotFound", f"未知工具: {name}")
            
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "content": [
                        {
                            "type": "text",
                            "text": result
                        }
                    ]
                }
            }
        except Exception as e:
            return self.error_response(request_id, "ToolExecutionFailed", str(e))
    
    def list_resources(self, request_id: int) -> Dict:
        """列出资源"""
        return {
            "jsonrpc": "2.0", 
            "id": request_id,
            "result": {
                "resources": [
                    {
                        "uri": "classroom://sensors/current",
                        "name": "当前传感器数据",
                        "description": "实时温度、湿度、光照数据",
                        "mimeType": "application/json"
                    },
                    {
                        "uri": "classroom://system/status",
                        "name": "系统状态", 
                        "description": "MQTT连接状态和设备信息",
                        "mimeType": "application/json"
                    }
                ]
            }
        }
    
    def read_resource(self, request_id: int, params: Dict) -> Dict:
        """读取资源"""
        uri = params.get("uri")
        
        try:
            if uri == "classroom://sensors/current":
                content = json.dumps({
                    **self.sensor_data,
                    'timestamp': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(self.sensor_data['updated_at']))
                }, indent=2, ensure_ascii=False)
            elif uri == "classroom://system/status":
                status = {
                    'mqtt_connected': self.mqtt_client.is_connected() if self.mqtt_client else False,
                    'mqtt_host': self.mqtt_config['host'],
                    'device_id': self.mqtt_config['device_id'],
                    'last_update': time.strftime('%Y-%m-%d %H:%M:%S'),
                    'sensors_available': list(self.sensor_data.keys())
                }
                content = json.dumps(status, indent=2, ensure_ascii=False)
            else:
                return self.error_response(request_id, "ResourceNotFound", f"未知资源: {uri}")
            
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "result": {
                    "contents": [
                        {
                            "uri": uri,
                            "mimeType": "application/json", 
                            "text": content
                        }
                    ]
                }
            }
        except Exception as e:
            return self.error_response(request_id, "ResourceReadFailed", str(e))
    
    def ping(self, request_id: int) -> Dict:
        """ping 请求"""
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {}
        }
    
    def error_response(self, request_id: int, code: str, message: str) -> Dict:
        """错误响应"""
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {
                "code": code,
                "message": message
            }
        }
    
    # 工具实现方法
    def control_light(self, args: Dict) -> str:
        """控制灯光"""
        action = args.get('action')
        if action not in ['on', 'off']:
            raise ValueError("action 必须是 'on' 或 'off'")
        
        message = 'a' if action == 'on' else 'b'
        if self.mqtt_client and self.mqtt_client.is_connected():
            self.mqtt_client.publish(f"{self.mqtt_config['device_id']}/cmd", message)
            return f"✅ 灯光控制命令已发送: {'开启灯光' if action == 'on' else '关闭灯光'}"
        else:
            return f"⚠️ MQTT 未连接，模拟操作: {'开启灯光' if action == 'on' else '关闭灯光'}"
    
    def control_beep(self, args: Dict) -> str:
        """控制报警器"""
        action = args.get('action')
        if action not in ['on', 'off']:
            raise ValueError("action 必须是 'on' 或 'off'")
        
        message = 'c' if action == 'on' else 'd'
        if self.mqtt_client and self.mqtt_client.is_connected():
            self.mqtt_client.publish(f"{self.mqtt_config['device_id']}/cmd", message)
            return f"✅ 报警器控制命令已发送: {'开启报警' if action == 'on' else '关闭报警'}"
        else:
            return f"⚠️ MQTT 未连接，模拟操作: {'开启报警' if action == 'on' else '关闭报警'}"
    
    def get_sensor_data(self, args: Dict) -> str:
        """获取传感器数据"""
        sensor_type = args.get('sensor_type', 'all')
        
        if sensor_type == 'all':
            data = self.sensor_data
        else:
            data = {sensor_type: self.sensor_data.get(sensor_type)}
        
        sensor_info = f"📊 传感器数据 ({sensor_type}):\n"
        for key, value in data.items():
            if value is not None and key != 'updated_at':
                if key == 'temperature':
                    sensor_info += f"🌡️ 温度: {value}°C\n"
                elif key == 'humidity':
                    sensor_info += f"💧 湿度: {value}%RH\n"
                elif key == 'light':
                    sensor_info += f"💡 光照: {value}\n"
        
        sensor_info += f"\n🕒 最后更新: {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(self.sensor_data['updated_at']))}"
        
        return sensor_info
    
    def get_system_status(self) -> str:
        """获取系统状态"""
        status_info = "🔧 系统状态:\n"
        status_info += f"🔗 MQTT 连接: {'✅ 已连接' if self.mqtt_client and self.mqtt_client.is_connected() else '❌ 未连接'}\n"
        status_info += f"🏠 MQTT 服务器: {self.mqtt_config['host']}\n"
        status_info += f"📱 设备ID: {self.mqtt_config['device_id']}\n"
        
        # 传感器状态
        active_sensors = [k for k, v in self.sensor_data.items() if v is not None and k != 'updated_at']
        status_info += f"📊 活跃传感器: {', '.join(active_sensors) if active_sensors else '无'}\n"
        
        return status_info
    
    def run(self):
        """运行服务器主循环"""
        logger.info("🚀 智能教室 MCP 服务器已启动，等待请求...")
        
        while True:
            try:
                line = sys.stdin.readline()
                if not line:
                    break
                
                line = line.strip()
                if not line:
                    continue
                    
                request = json.loads(line)
                response = self.handle_request(request)
                
                if response:
                    print(json.dumps(response), file=sys.stdout)
                    sys.stdout.flush()
                    
            except json.JSONDecodeError as e:
                error_response = self.error_response(1, "ParseError", f"JSON 解析错误: {e}")
                print(json.dumps(error_response), file=sys.stdout)
                sys.stdout.flush()
            except Exception as e:
                error_response = self.error_response(1, "InternalError", f"内部错误: {e}")
                print(json.dumps(error_response), file=sys.stdout)
                sys.stdout.flush()

def main():
    """主函数"""
    server = SmartClassroomMCPServer()
    server.run()

if __name__ == "__main__":
    main()
