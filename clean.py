import os
import pandas as pd
import tqdm as tqdm
import numpy as np
import re
import warnings

warnings.filterwarnings('ignore')

path = r'E:\work\同事\王以博\学习掘进数据副本'
files = os.listdir(path)  # 文件夹下的所有文件名
risidual_data = pd.DataFrame()
error_file = []
for file in tqdm.tqdm(files):
    # try:
    file_path = os.path.join(path, file)
    # 读取文件
    df = pd.read_csv(file_path, sep=',', encoding='gbk', engine='python', index_col=False, skipfooter=1, skiprows=[1],
                     usecols=['时间', '盾头里程（切口）', '总推力', '刀盘转矩','刀盘转速点位信息'])
    df.rename(columns={'时间': 'time', '盾头里程（切口）': 'mile',  '总推力': 'thrust','刀盘转速点位信息': 'rpm', '刀盘转矩': 'torque'}, inplace=True)
    df = df.loc[:, ['time', 'mile', 'thrust', 'rpm', 'torque']]
    df = pd.concat([risidual_data, df], axis=0).reset_index(drop=True)
    df['torque'] = np.abs(df['torque'])

    # 判定TBM运行状态
    # valid_data = df[(df.thrust > 0) & (df.penetration < 20)]
    valid_data = df[df.rpm > 0]

    if len(valid_data) == 0:
        continue
    valid_data['timestamp'] = pd.to_datetime(valid_data['time']).astype('int64') // 10 ** 9
    # 提取掘进步
    dif_time = (valid_data['timestamp']).diff()
    interrupt_list = list(dif_time[dif_time > 120].index - 1)  # 两个掘进步之间间隔需大于120s
    interrupt_list.insert(0, valid_data.index[0])
    interrupt_list.append(valid_data.index[-1])
    data_list = []  # 设置空列表存储每天的掘进步
    valid_data=valid_data.drop(columns=['timestamp'])
    if len(interrupt_list) == 2:
        risidual_data = valid_data.loc[interrupt_list[0]:interrupt_list[1], :]
        continue
    else:
        for i in range(len(interrupt_list) - 2):
            temp_data = valid_data.loc[interrupt_list[i]:interrupt_list[i + 1], :]  # 保存间隔大于120s掘进步
            total_num = temp_data.shape[0]
            if total_num > 600:  # 步进时间小于600s的丢弃
                data_list.append(temp_data)
        risidual_data = valid_data.loc[interrupt_list[i + 1]:interrupt_list[i + 2], :]
    if file == files[-1]:
        data_list.append(risidual_data)
print(f"运行结果为：{data_list}")
    #save_path = r'E:\掘进性能预测模型\转速阈值掘进步'
    #for i in range(len(data_list)):
       # step_data = data_list[i]
        #nam = '{}第{:02d}步.csv'.format(re.sub('.csv', '', file), i + 1)
        #file_save_path = os.path.join(save_path, nam)
       # step_data.to_csv(file_save_path, encoding='gbk', index=False)  # 保存文件
# except:
#     error_file.append(file)
#     continue
# pd.Series(error_file).to_csv(r'C:\Users\流动性\Desktop\报错文件.xlsx', encoding='gbk')