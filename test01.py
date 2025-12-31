import os
import pandas as pd
import tqdm as tqdm
import numpy as np
import re
import warnings

warnings.filterwarnings('ignore')

# 配置参数
DATA_PATH = r'E:\work\同事\王以博\学习掘进数据副本'  # 数据文件路径
TIME_THRESHOLD = 120  # 掘进步时间间隔阈值（秒）
STEP_THRESHOLD = 600  # 步进数据量阈值

# 路径安全检查函数
def safe_join(base_path, file_name):
    """安全拼接路径，防止路径遍历攻击"""
    safe_path = os.path.abspath(os.path.join(base_path, file_name))
    base_path = os.path.abspath(base_path)
    if not safe_path.startswith(base_path):
        raise ValueError(f"不安全的文件路径: {file_name}")
    return safe_path

# 初始化变量
residual_data = pd.DataFrame()  # 拼写修正：risidual_data → residual_data
error_files = []  # 存储错误文件列表
total_data_list = []  # 全局数据列表，存储所有有效掘进步数据

# 获取所有CSV文件
files = [f for f in os.listdir(DATA_PATH) if f.lower().endswith('.csv')]

for file in tqdm.tqdm(files, desc="处理文件"):
    try:
        file_path = safe_join(DATA_PATH, file)
        
        # 读取文件
        df = pd.read_csv(
            file_path, 
            sep=',', 
            encoding='gbk', 
            engine='python', 
            index_col=False, 
            skipfooter=1, 
            skiprows=[1],
            usecols=['时间', '盾头里程（切口）', '总推力', '刀盘转矩', '刀盘转速点位信息']
        )
        
        # 重命名列
        df.rename(
            columns={
                '时间': 'time', 
                '盾头里程（切口）': 'mile',  
                '总推力': 'thrust',
                '刀盘转速点位信息': 'rpm', 
                '刀盘转矩': 'torque'
            }, 
            inplace=True
        )
        
        # 确保列顺序一致
        df = df[['time', 'mile', 'thrust', 'rpm', 'torque']]
        
        # 时间格式标准化处理
        df['time'] = df['time'].astype(str).str.strip()
        df['time'] = df['time'].str.replace('/', '-', regex=False)
        df['time'] = df['time'].str.replace(r'^(\d{4}-\d{1,2}-\d{1,2} \d{1,2}:\d{2})$', r'\1:00', regex=True)
        
        # 合并数据（保留历史残留数据）
        df = pd.concat([residual_data, df], axis=0).reset_index(drop=True)
        
        # 计算绝对扭矩值
        df['torque'] = np.abs(df['torque'])
        
        # 判定TBM运行状态 - 仅保留有转速的数据
        valid_data = df[df.rpm > 0].copy()  # 使用copy避免SettingWithCopyWarning
        
        if len(valid_data) == 0:
            residual_data = pd.DataFrame()  # 清空残留数据
            continue
        
        # 时间转换与验证
        valid_data['timestamp'] = pd.to_datetime(
            valid_data['time'], 
            format='%Y-%m-%d %H:%M:%S', 
            errors='coerce'
        )
        
        # 过滤掉时间转换失败的记录
        invalid_time_mask = pd.isna(valid_data['timestamp'])
        if invalid_time_mask.any():
            print(f"文件 {file} 中有 {invalid_time_mask.sum()} 行时间格式错误，已过滤")
            valid_data = valid_data[~invalid_time_mask]
        
        if len(valid_data) == 0:
            residual_data = pd.DataFrame()
            continue
        
        # 计算时间差，提取掘进步
        dif_time = valid_data['timestamp'].diff().dt.total_seconds()
        interrupt_indices = list(dif_time[dif_time > TIME_THRESHOLD].index - 1)
        
        # 添加起始和结束索引
        interrupt_indices.insert(0, valid_data.index[0])
        interrupt_indices.append(valid_data.index[-1])
        
        # 移除时间戳列，减少内存使用
        valid_data = valid_data.drop(columns=['timestamp'])
        
        current_file_data = []  # 当前文件的有效掘进步数据
        
        # 处理掘进步数据
        if len(interrupt_indices) == 2:
            # 只有一个掘进步，保存到残留数据中
            residual_data = valid_data.loc[interrupt_indices[0]:interrupt_indices[1], :]
        else:
            # 处理多个掘进步
            for i in range(len(interrupt_indices) - 2):
                temp_data = valid_data.loc[interrupt_indices[i]:interrupt_indices[i + 1], :]
                if temp_data.shape[0] > STEP_THRESHOLD:
                    current_file_data.append(temp_data)
            
            # 修复循环变量作用域问题：使用列表索引而非循环变量
            if len(interrupt_indices) >= 2:
                residual_data = valid_data.loc[interrupt_indices[-2]:interrupt_indices[-1], :]
            else:
                residual_data = pd.DataFrame()
        
        # 将当前文件的有效数据添加到全局列表
        total_data_list.extend(current_file_data)
        
    except Exception as e:
        error_files.append(file)
        print(f"处理文件 {file} 时出错: {str(e)}")
        continue

# 处理最后一个文件的残留数据
if len(residual_data) > 0 and residual_data.shape[0] > STEP_THRESHOLD:
    total_data_list.append(residual_data)

# 显示处理结果
print("\n" + "="*40)
print("处理结果摘要")
print("="*40)
print(f"总文件数: {len(files)}")
print(f"成功处理: {len(files) - len(error_files)}")
print(f"错误文件: {len(error_files)}")
print(f"提取掘进步数: {len(total_data_list)}")
print("="*40)

# 显示每个掘进步的详细信息
if total_data_list:
    print("\n各掘进步详细信息:")
    for i, step_data in enumerate(total_data_list, 1):
        time_range = f"{step_data['time'].iloc[0]} 至 {step_data['time'].iloc[-1]}"
        print(f"  第{i}步: {step_data.shape[0]}条记录 | 时间范围: {time_range}")

# 保存错误文件列表
if error_files:
    error_file_path = os.path.join(os.getcwd(), "error_files.csv")
    pd.Series(error_files, name="错误文件").to_csv(error_file_path, encoding='gbk', index=False)
    print(f"\n错误文件列表已保存至: {error_file_path}")

print("\n处理完成！")