package com.xinhuachao.platform.collaboration;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;
import static com.xinhuachao.platform.models.ModelSchema.bad;

record PortalComparisonPeriod(LocalDate from, LocalDate to) {
 static List<PortalComparisonPeriod> recent(String period, LocalDate start, LocalDate end) {
  if (period.isEmpty()) return List.of();
  int months = switch (period) {
   case "week" -> 0;
   case "month" -> 1;
   case "quarter" -> 3;
   case "year" -> 12;
   default -> throw bad("指标比较周期无效");
  };
  boolean full = end.plusDays(1).equals(start.plusMonths(months));
  var periods = new ArrayList<PortalComparisonPeriod>(8);
  for (int i=7; i>=0; i--) {
   LocalDate from = months==0 ? start.minusWeeks(i) : start.minusMonths((long)i*months);
   LocalDate to = months==0 ? end.minusWeeks(i) : full ? from.plusMonths(months).minusDays(1) : end.minusMonths((long)i*months);
   periods.add(new PortalComparisonPeriod(from,to));
  }
  return periods;
 }
}
