package com.xinhuachao.platform.org;

import java.util.List;
import org.apache.ibatis.annotations.Mapper;
import org.apache.ibatis.annotations.Select;

@Mapper
public interface OrgMapper {
    record Unit(String id, String parentId, String name, int sortOrder,String kind,boolean enabled,int version) {}
    @Select("SELECT id,parent_id AS parentId,name,sort_order AS sortOrder,kind,enabled,version FROM org_unit WHERE deleted_at IS NULL ORDER BY sort_order,created_at,id")
    List<Unit> list();
}
