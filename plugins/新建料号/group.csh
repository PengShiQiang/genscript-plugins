#!$GENESIS_HOME/bin/csh -f
# ============================================================
# group.csh — 打开 step 并设置 group 上下文
# 供脚本库「插件程序」（新建料号/输入页设置/图层重命名等）调用：
#   script_run,name=<exe同级>/group.csh,dirmode=global,params=,env1=JOB=<job>,env2=STEP=<step>
# ============================================================
if (! $?JOB) then
    echo "ERROR: JOB 环境变量未设置"
    exit 1
endif
if (! $?STEP) then
    echo "ERROR: STEP 环境变量未设置"
    exit 1
endif
COM open_entity,job=$JOB,type=step,name=$STEP
set group=`echo ''$COMANS''`
echo "open_entity COMANS=$COMANS -> group=$group"
AUX set_group,group=$group
echo "set_group done: $group"
